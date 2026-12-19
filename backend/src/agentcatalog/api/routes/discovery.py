"""Start a public discovery and follow it (poll the run, or stream its events with SSE)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from agentcatalog.api.deps import (
    get_catalog_repo,
    get_discover,
    get_fetch_official,
    get_run_repo,
    get_verification_repo,
)
from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.discovery.runs import DiscoveryRun, DiscoveryRunRepository, RunNotFound
from agentcatalog.discovery.service import DiscoverFn, run_public_discovery
from agentcatalog.verify.service import FetchFn, VerificationRepository

router = APIRouter(prefix="/api/discoveries", tags=["discovery"])


def normalize_url(value: str) -> str:
    value = value.strip()
    if "://" not in value:
        value = f"https://{value}"
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("must be an http(s) URL, for example https://www.brevo.com")
    return value


class StartDiscovery(BaseModel):
    product_url: str = Field(max_length=2048, examples=["https://www.brevo.com"])
    # optional: skip the search and read these OpenAPI/Swagger URLs (or an index page of specs)
    spec_urls: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("product_url")
    @classmethod
    def _product_url(cls, value: str) -> str:
        return normalize_url(value)

    @field_validator("spec_urls")
    @classmethod
    def _spec_urls(cls, values: list[str]) -> list[str]:
        return [normalize_url(v) for v in values if v.strip()]


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def start_discovery(
    body: StartDiscovery,
    background: BackgroundTasks,
    runs: Annotated[DiscoveryRunRepository, Depends(get_run_repo)],
    catalog: Annotated[CatalogRepository, Depends(get_catalog_repo)],
    discover: Annotated[DiscoverFn, Depends(get_discover)],
    verifications: Annotated[VerificationRepository, Depends(get_verification_repo)],
    fetch: Annotated[FetchFn, Depends(get_fetch_official)],
) -> DiscoveryRun:
    run = await runs.create(body.product_url, body.spec_urls)
    background.add_task(run_public_discovery, run.id, runs, catalog, discover, verifications, fetch)
    return run


@router.get("")
async def list_discoveries(
    runs: Annotated[DiscoveryRunRepository, Depends(get_run_repo)], limit: int = 20
) -> list[DiscoveryRun]:
    return await runs.recent(min(max(limit, 1), 100))


@router.get("/{run_id}")
async def get_discovery(run_id: str, runs: Annotated[DiscoveryRunRepository, Depends(get_run_repo)]) -> DiscoveryRun:
    try:
        return await runs.get(run_id)
    except RunNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no discovery run {run_id}") from None


STREAM_POLL_SECONDS = 0.5
FINISHED = ("succeeded", "failed")


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/{run_id}/events")
async def stream_discovery(
    run_id: str, request: Request, runs: Annotated[DiscoveryRunRepository, Depends(get_run_repo)]
) -> StreamingResponse:
    """Server-Sent Events: one `progress` event per run event as it happens, then `end`
    with the finished run. A client that connects late gets the earlier events first."""
    try:
        await runs.get(run_id)
    except RunNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no discovery run {run_id}") from None

    async def events() -> AsyncIterator[str]:
        sent_at: str | None = None
        sent_count = 0
        while True:
            run = await runs.get(run_id)
            # events are capped (oldest dropped), so find new ones by time + count, not by index
            new = [e for e in run.events if sent_at is None or e.at >= sent_at]
            new = new[sent_count:] if sent_at is not None else new
            for event in new:
                yield _sse("progress", event.model_dump())
            if new:
                last = new[-1].at
                sent_count = sum(1 for e in run.events if e.at == last)
                sent_at = last
            if run.status in FINISHED:
                yield _sse("end", run.model_dump(exclude={"events"}))
                return
            if await request.is_disconnected():
                return
            await asyncio.sleep(STREAM_POLL_SECONDS)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
