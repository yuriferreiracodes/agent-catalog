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
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.runs import DiscoveryRunRepository, RunResult

log = logging.getLogger(__name__)

DiscoverFn = Callable[..., tuple[CatalogMeta, list[Action]]]


class NothingFound(RuntimeError):
    pass


async def known_private_actions(catalog: CatalogRepository, product: str) -> list[Action]:
    """Private actions of the current version, so a new public discovery keeps them."""
    try:
        _, actions = await catalog.load_all(product)
    except NotFound:
        return []
    return [a for a in actions if a.visibility == "private"]


async def run_public_discovery(
    run_id: str,
    runs: DiscoveryRunRepository,
    catalog: CatalogRepository,
    discover: DiscoverFn = discover_public,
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
        version, created = await catalog.save(meta, actions, source="discover")
        state = f"saved as version {version.version}" if created else f"no changes, kept version {version.version}"
        await runs.add_event(run_id, "saved", f"{len(actions)} actions {state}", {"version": version.version})
        await runs.succeed(
            run_id,
            RunResult(
                product=version.product,
                version=version.version,
                new_version=created,
                counts=version.counts,
                skipped_operations=skipped,
            ),
        )
    except Exception as exc:  # background task boundary: every failure must end up on the run
        log.exception("discovery run %s failed", run_id)
        await runs.add_event(run_id, "error", str(exc))
        await runs.fail(run_id, f"{exc.__class__.__name__}: {exc}")
