"""Start a public discovery and follow it."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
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


def _normalize_url(value: str) -> str:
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
        return _normalize_url(value)

    @field_validator("spec_urls")
    @classmethod
    def _spec_urls(cls, values: list[str]) -> list[str]:
        return [_normalize_url(v) for v in values if v.strip()]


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
