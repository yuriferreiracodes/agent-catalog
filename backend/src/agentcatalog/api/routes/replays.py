"""Run catalog actions over HTTP and read their replay evidence."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from agentcatalog.api.deps import get_replays
from agentcatalog.catalog.repository import NotFound
from agentcatalog.replay.service import ReplayRecord, ReplayService, RunRequest

router = APIRouter(tags=["replays"])
Service = Annotated[ReplayService, Depends(get_replays)]


@router.post("/api/catalogs/{product}/actions/{action_id}/run")
async def run_action(product: str, action_id: str, body: RunRequest, service: Service) -> ReplayRecord:
    """Run one action with the connected account, check the result in the product, save the
    evidence. A write runs only with `confirm: true`; otherwise `outcome` is
    `needs_confirmation` and nothing is sent. The answer is redacted."""
    try:
        return await service.run(product, action_id, body)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None


@router.get("/api/replays/{product}")
async def list_replays(
    product: str,
    service: Service,
    action_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,  # pages, newest first: a client reads until a page is short
) -> list[ReplayRecord]:
    return await service.replays.list(product, action_id, limit, offset)


@router.get("/api/replays/{product}/{replay_id}")
async def get_replay(product: str, replay_id: str, service: Service) -> ReplayRecord:
    found = await service.replays.get(replay_id)
    if found is None or found.product != product:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no replay {replay_id}")
    return found
