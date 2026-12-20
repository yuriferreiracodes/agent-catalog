"""Read the catalogs saved in MongoDB."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from agentcatalog.api.deps import get_catalog_repo, get_fetch_official, get_verification_repo
from agentcatalog.catalog.invocation import input_example, input_schema
from agentcatalog.catalog.model import Action, ActionSummary, Visibility
from agentcatalog.catalog.repository import CatalogRepository, CatalogVersion, NotFound
from agentcatalog.discovery.service import verify_version
from agentcatalog.verify.service import FetchFn, NoSpecSources, VerificationRepository

router = APIRouter(prefix="/api/catalogs", tags=["catalog"])
Repo = Annotated[CatalogRepository, Depends(get_catalog_repo)]
Verifications = Annotated[VerificationRepository, Depends(get_verification_repo)]


def _not_found(exc: NotFound) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, str(exc))


@router.get("")
async def list_catalogs(repo: Repo) -> list[CatalogVersion]:
    """The latest version of every product."""
    return [v for p in await repo.products() if (v := await repo.latest(p)) is not None]


@router.get("/{product}/versions")
async def list_versions(product: str, repo: Repo) -> list[CatalogVersion]:
    return await repo.list_versions(product)


@router.get("/{product}/actions")
async def search_actions(
    product: str,
    repo: Repo,
    visibility: Visibility | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    version: int | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,  # pages: a client reads until a page is short
) -> list[ActionSummary]:
    try:
        return await repo.search(product, version=version, visibility=visibility, text=q, limit=limit, offset=offset)
    except NotFound as exc:
        raise _not_found(exc) from None


@router.get("/{product}/actions/{action_id}")
async def get_action(product: str, action_id: str, repo: Repo, version: int | None = None) -> Action:
    try:
        return await repo.get_action(product, action_id, version)
    except NotFound as exc:
        raise _not_found(exc) from None


@router.get("/{product}/actions/{action_id}/inputs")
async def action_inputs(product: str, action_id: str, repo: Repo) -> dict[str, Any]:
    """What to send to run the action: its input JSON Schema and a skeleton with the required fields."""
    try:
        action = await repo.get_action(product, action_id)
    except NotFound as exc:
        raise _not_found(exc) from None
    return {
        "schema": input_schema(action),
        "example": input_example(action),
        "requires_confirmation": action.requires_confirmation,
        "routes": ["public", "private"] if action.replay_hints.get("private_endpoint") else [],
    }


@router.post("/{product}/verifications")
async def run_verification(
    product: str,
    repo: Repo,
    verifications: Verifications,
    fetch: Annotated[FetchFn, Depends(get_fetch_official)],
    version: int | None = None,
) -> dict[str, Any]:
    """Compare a catalog version (default: latest) with the official spec and save the report."""
    try:
        found, actions = await repo.load_all(product, version)
        return await verify_version(product, found.version, actions, found.meta.spec_sources, verifications, fetch)
    except NotFound as exc:
        raise _not_found(exc) from None
    except NoSpecSources as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None


@router.get("/{product}/verifications/latest")
async def latest_verification(product: str, verifications: Verifications, version: int | None = None) -> dict[str, Any]:
    found = await verifications.latest(product, version)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no verification for {product}")
    return found
