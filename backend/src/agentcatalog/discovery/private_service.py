"""Run private discovery end to end and save the result as a catalog version.

    record (auto-explore with the session, a HAR upload, or the CLI recorder)
      -> private actions + redacted captures (private.py)
      -> merge with the public catalog: public / private / both (classify.py)
      -> new catalog version in MongoDB + captures in MongoDB

Private actions found earlier are kept, unless the new capture has the same endpoint
(then the new one replaces it) or `replace=True` ("start fresh": only this capture counts).
Recording is blocking (Playwright, sync API), so it runs
in a worker thread, like public discovery.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from agentcatalog.catalog.classify import classify, path_signature
from agentcatalog.catalog.model import Action, AuthMethod, CatalogMeta, product_slug
from agentcatalog.catalog.repository import CatalogRepository, CatalogVersion
from agentcatalog.catalog.store import now_iso
from agentcatalog.discovery.describe import DescribeFn, default_describe
from agentcatalog.discovery.evidence import CaptureRepository
from agentcatalog.discovery.private import PrivateResult, discover_private, evidence_ref
from agentcatalog.discovery.public import product_name
from agentcatalog.discovery.runs import DiscoveryRunRepository, RunResult
from agentcatalog.discovery.spec_finder import Emit

log = logging.getLogger(__name__)

RecordFn = Callable[[Emit], list[dict[str, Any]]]  # emit -> HAR entries
SESSION_AUTH = AuthMethod(
    id="session",
    kind="session",
    location="cookie",
    description="The user's signed-in browser session (cookies). Private actions need it.",
    how_to_get="Connections > Browser session: sign in in a window, or paste one signed-in request as cURL.",
)


def with_session_auth(meta: CatalogMeta, actions: list[Action]) -> CatalogMeta:
    """A catalog with web app actions needs the session login method: without it the executor has no way to
    send the session, and every private action fails after a new public discovery."""
    needs = any("session" in a.auth or a.replay_hints.get("private_endpoint") for a in actions)
    if not needs or any(m.id == "session" for m in meta.auth_methods):
        return meta
    return meta.model_copy(update={"auth_methods": [*meta.auth_methods, SESSION_AUTH]})


PRIVATE_HINTS = {"private_endpoint", "same_as", "calls_seen", "sent_during_capture", "headers_seen"}


class NoPrivateActions(RuntimeError):
    pass


def without_captures(action: Action) -> Action:
    """A public action as the spec gives it: no capture source, no private endpoint."""
    hints = {k: v for k, v in action.replay_hints.items() if k not in PRIVATE_HINTS}
    sources = [s for s in action.sources if s.kind != "capture"]
    return action.model_copy(update={"visibility": "public", "sources": sources, "replay_hints": hints})


def endpoint_key(method: str, base_url: str, path: str) -> tuple[str, str, str]:
    return method, base_url, path_signature(path)


def merge_private(old: list[Action], new: list[Action], noise: set[tuple[str, str, str]] | None = None) -> list[Action]:
    """New captures replace old ones for the same endpoint; other old ones are kept. A small HAR's
    "noise" verdict does not remove what another capture found (the LLM called proven segment reads
    noise once): only "start fresh" does. `noise` stays in the signature for the run's report."""
    replaced = {endpoint_key(a.method, a.base_url, a.path) for a in new}
    kept = [a for a in old if endpoint_key(a.method, a.base_url, a.path) not in replaced]
    taken = {a.id for a in new}
    for action in kept:
        base, n = action.id, 2
        while action.id in taken:
            action.id, n = f"{base}_{n}", n + 1
        taken.add(action.id)
    return [*new, *kept]


def _rename(action: Action, new_id: str, result: PrivateResult, product: str) -> None:
    """A new action gets another id: its capture source and its capture record follow it."""
    old_id = action.id
    action.id = new_id
    for source in action.sources:
        if source.kind == "capture" and source.ref == evidence_ref(product, old_id):
            source.ref = evidence_ref(product, new_id)
    if (capture := result.captures.pop(old_id, None)) is not None:
        result.captures[new_id] = {**capture, "action_id": new_id}


def keep_ids(old: list[Action], result: PrivateResult, product: str) -> None:
    """An endpoint already in the catalog keeps its action id when the LLM names it again: replays,
    checks and the reviewer's links point at that id. The new name and description still apply.
    A new endpoint whose name is already taken by another endpoint gets a new id (`_2`), so the old
    action keeps its id and its capture (the same capture id would replace the old one in MongoDB)."""
    known = {endpoint_key(a.method, a.base_url, a.path): a.id for a in old}
    taken = {a.id for a in result.actions}
    for action in result.actions:
        old_id = known.get(endpoint_key(action.method, action.base_url, action.path))
        if old_id is None or old_id == action.id or old_id in taken:
            continue
        taken.discard(action.id)
        taken.add(old_id)
        _rename(action, old_id, result, product)
    old_ids = {a.id: endpoint_key(a.method, a.base_url, a.path) for a in old}
    for action in result.actions:
        other = old_ids.get(action.id)
        if other is None or other == endpoint_key(action.method, action.base_url, action.path):
            continue
        base, n = action.id, 2
        while f"{base}_{n}" in taken or f"{base}_{n}" in old_ids:
            n += 1
        taken.discard(action.id)
        taken.add(f"{base}_{n}")
        _rename(action, f"{base}_{n}", result, product)


async def current_catalog(catalog: CatalogRepository, product_url: str) -> tuple[CatalogMeta, list[Action]]:
    """The latest version, or an empty catalog for a product with no public discovery yet."""
    slug = product_slug(product_name(product_url))
    found: CatalogVersion | None = await catalog.latest(slug)
    if found is None:
        meta = CatalogMeta(product=product_name(product_url), product_url=product_url, generated_at=now_iso())
        return meta, []
    _, actions = await catalog.load_all(slug)
    return found.meta, actions


async def save_private(
    catalog: CatalogRepository,
    captures: CaptureRepository,
    product_url: str,
    entries: list[dict[str, Any]],
    origin: str,
    describe: DescribeFn = default_describe,
    emit: Emit | None = None,
    replace: bool = False,
) -> tuple[CatalogVersion, bool, PrivateResult]:
    """Shared by the API run and the CLI."""
    meta, actions = await current_catalog(catalog, product_url)
    public = [a for a in actions if a.visibility in ("public", "both")]
    old_private = [a for a in actions if a.visibility == "private"]
    if replace:
        public, old_private = [without_captures(a) for a in public], []
    result = await asyncio.to_thread(
        discover_private, entries, meta.slug, product_url, public, now_iso(), origin, describe, emit or _quiet
    )
    if not result.actions:
        raise NoPrivateActions(
            f"no business actions in {result.calls_kept} API calls ({result.calls_total} calls captured): "
            "open more pages of the app, or check the session"
        )
    keep_ids(old_private, result, meta.slug)
    noise = {endpoint_key(*_split_key(k)) for k in result.noise}
    merged = classify(public, merge_private(old_private, result.actions, noise))
    meta = with_session_auth(meta.model_copy(update={"generated_at": now_iso()}), merged)
    version, created = await catalog.save(meta, merged, source="capture")
    await captures.save(meta.slug, result.captures)
    return version, created, result


def _split_key(key: str) -> tuple[str, str, str]:
    """'GET https://app.acme.com/a/{id}' -> ('GET', 'https://app.acme.com', '/a/{id}')"""
    method, url = key.split(" ", 1)
    parts = urlsplit(url)
    return method, f"{parts.scheme}://{parts.netloc}", parts.path or "/"


def _quiet(*_: Any, **__: Any) -> None:
    pass


async def run_private_discovery(
    run_id: str,
    runs: DiscoveryRunRepository,
    catalog: CatalogRepository,
    captures: CaptureRepository,
    record: RecordFn,
    origin: str,
    describe: DescribeFn = default_describe,
    replace: bool = False,
) -> None:
    loop = asyncio.get_running_loop()
    run = await runs.mark_running(run_id)

    def emit(stage: str, message: str, **data: Any) -> None:
        asyncio.run_coroutine_threadsafe(runs.add_event(run_id, stage, message, data), loop).result(timeout=10)

    try:
        entries = await asyncio.to_thread(record, emit)
        await runs.add_event(run_id, "recorded", f"{len(entries)} network calls captured")
        version, created, found = await save_private(
            catalog, captures, run.product_url, entries, origin, describe, emit, replace
        )
        state = f"saved as version {version.version}" if created else f"no changes, kept version {version.version}"
        await runs.add_event(run_id, "saved", f"{version.counts.get('total', 0)} actions {state}")
        both = sum(1 for a in found.actions if a.replay_hints.get("same_as"))
        result = RunResult(
            product=version.product,
            version=version.version,
            new_version=created,
            counts=version.counts,
            private_found=len(found.actions),
            same_as_public=both,
            noise_skipped=len(found.noise),
            named_by=found.named_by,
        )
        await runs.succeed(run_id, result)
    except Exception as exc:  # background task boundary: every failure must end up on the run
        log.exception("private discovery run %s failed", run_id)
        await runs.add_event(run_id, "error", str(exc))
        await runs.fail(run_id, f"{exc.__class__.__name__}: {exc}")
