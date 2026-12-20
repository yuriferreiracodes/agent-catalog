"""Run public discovery end to end and save the result as a catalog version.

    product URL (or spec URLs) -> specs -> actions -> classify with known private
    actions -> new catalog version in MongoDB (only if something changed)

Discovery itself is plain blocking code (httpx), so it runs in a worker thread.
Its progress events are written to the run document as they happen.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from agentcatalog.catalog.classify import classify
from agentcatalog.catalog.model import Action, CatalogMeta
from agentcatalog.catalog.repository import CatalogRepository, NotFound
from agentcatalog.discovery.private_service import with_session_auth
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.runs import DiscoveryRunRepository, RunResult
from agentcatalog.verify.openapi_diff import fetch_official
from agentcatalog.verify.service import FetchFn, VerificationRepository, verify_actions

log = logging.getLogger(__name__)

DiscoverFn = Callable[..., tuple[CatalogMeta, list[Action]]]


class NothingFound(RuntimeError):
    pass


WEB_APP_HINTS = {"same_as", "calls_seen", "sent_during_capture", "headers_seen"}


def web_app_side(action: Action) -> Action | None:
    """The private half of a `both` action: the web app's own endpoint and its capture,
    pointing (`same_as`) to the public action, so `classify` folds it in again."""
    endpoint = action.replay_hints.get("private_endpoint")
    captures = [s for s in action.sources if s.kind == "capture"]
    if action.visibility != "both" or not endpoint or not captures:
        return None
    hints = {k: v for k, v in action.replay_hints.items() if k in WEB_APP_HINTS}
    return action.model_copy(
        update={
            "visibility": "private",
            "base_url": endpoint["base_url"],
            "path": endpoint["path"],
            "auth": ["session"],
            "sources": captures,
            "replay_hints": {**hints, "same_as": action.id, "linked_before": True},
            "parameters": [],
            "request_body": None,
            "responses": {},
        }
    )


async def known_private_actions(catalog: CatalogRepository, product: str) -> list[Action]:
    """What the web app showed us in the current version (private actions, and the web app
    half of `both` actions), so a new public discovery keeps them."""
    try:
        _, actions = await catalog.load_all(product)
    except NotFound:
        return []
    private = [a for a in actions if a.visibility == "private"]
    return private + [side for a in actions if (side := web_app_side(a)) is not None]


async def verify_version(
    product: str,
    version: int,
    actions: list[Action],
    spec_urls: list[str],
    verifications: VerificationRepository,
    fetch: FetchFn = fetch_official,
) -> dict[str, Any]:
    data = await asyncio.to_thread(verify_actions, actions, spec_urls, fetch)
    return await verifications.save(product, version, data)


async def run_public_discovery(
    run_id: str,
    runs: DiscoveryRunRepository,
    catalog: CatalogRepository,
    discover: DiscoverFn = discover_public,
    verifications: VerificationRepository | None = None,
    fetch: FetchFn = fetch_official,
) -> None:
    loop = asyncio.get_running_loop()
    run = await runs.mark_running(run_id)
    skipped = 0

    def emit(stage: str, message: str, **data: Any) -> None:
        """Called from the worker thread: hand the write to the event loop and wait."""
        nonlocal skipped
        skipped += stage == "skipped"
        asyncio.run_coroutine_threadsafe(runs.add_event(run_id, stage, message, data), loop).result(timeout=10)

    try:
        meta, public = await asyncio.to_thread(discover, run.product_url, run.spec_urls or None, emit)
        if not public:
            raise NothingFound("no public actions found; try giving the OpenAPI URL")
        actions = classify(public, await known_private_actions(catalog, meta.slug))
        meta = with_session_auth(meta, actions)
        version, created = await catalog.save(meta, actions, source="discover")
        state = f"saved as version {version.version}" if created else f"no changes, kept version {version.version}"
        await runs.add_event(run_id, "saved", f"{len(actions)} actions {state}", {"version": version.version})
        result = RunResult(
            product=version.product,
            version=version.version,
            new_version=created,
            counts=version.counts,
            skipped_operations=skipped,
        )
        if verifications is not None:
            await _verify_after_discovery(run_id, runs, verifications, result, actions, meta.spec_sources, fetch)
        await runs.succeed(run_id, result)
    except Exception as exc:  # background task boundary: every failure must end up on the run
        log.exception("discovery run %s failed", run_id)
        await runs.add_event(run_id, "error", str(exc))
        await runs.fail(run_id, f"{exc.__class__.__name__}: {exc}")


async def _verify_after_discovery(
    run_id: str,
    runs: DiscoveryRunRepository,
    verifications: VerificationRepository,
    result: RunResult,
    actions: list[Action],
    spec_urls: list[str],
    fetch: FetchFn,
) -> None:
    """Check the new version against the official spec. A failed check is reported on
    the run but does not fail it: the catalog was saved."""
    await runs.add_event(run_id, "verify", "Comparing the catalog with the official spec")
    try:
        data = await verify_version(result.product, result.version, actions, spec_urls, verifications, fetch)
    except Exception as exc:  # network or spec problems: report, keep the run
        await runs.add_event(run_id, "verify", f"Verification could not run: {exc}")
        return
    s = data["summary"]
    result.verification_ok, result.coverage_percent = data["ok"], s["coverage_percent"]
    await runs.add_event(
        run_id,
        "verified",
        f"{'PASS' if data['ok'] else 'FAIL'}: coverage {s['coverage_percent']}%, missing {s['missing']}, "
        f"mismatches {s['mismatches']}, duplicates {s['duplicate_errors']}",
        {"ok": data["ok"], "coverage_percent": s["coverage_percent"]},
    )
