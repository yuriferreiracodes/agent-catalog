"""Start a private discovery: auto-explore with the connected session, or a HAR upload.

Progress is read like any run: GET /api/discoveries/{run_id}.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, field_validator, model_validator

from agentcatalog.api.deps import (
    get_ai_explore,
    get_captures,
    get_catalog_repo,
    get_connections,
    get_describe,
    get_explore,
    get_llm,
    get_run_repo,
)
from agentcatalog.api.routes.discovery import normalize_url
from agentcatalog.catalog.model import product_slug
from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.connections.service import ConnectionService
from agentcatalog.discovery.ai_explorer import llm_decider, rules_decider
from agentcatalog.discovery.capture import CaptureError, load_har
from agentcatalog.discovery.describe import DescribeFn
from agentcatalog.discovery.evidence import CaptureRepository
from agentcatalog.discovery.private_service import run_private_discovery
from agentcatalog.discovery.public import product_name
from agentcatalog.discovery.recorder import in_domain
from agentcatalog.discovery.runs import DiscoveryRun, DiscoveryRunRepository
from agentcatalog.discovery.safety import Limits
from agentcatalog.discovery.spec_finder import registrable_domain
from agentcatalog.llm import LLM

router = APIRouter(prefix="/api/discoveries/private", tags=["discovery"])
MAX_HAR_BYTES = 50 * 1024 * 1024

Runs = Annotated[DiscoveryRunRepository, Depends(get_run_repo)]
Catalog = Annotated[CatalogRepository, Depends(get_catalog_repo)]
Captures = Annotated[CaptureRepository, Depends(get_captures)]
Describe = Annotated[DescribeFn, Depends(get_describe)]


class StartExplore(BaseModel):
    product_url: str = Field(max_length=2048, examples=["https://www.brevo.com"])
    # ai: an LLM looks at each screen and picks the next step (rules when there is no LLM key)
    # links: follow the app's own links, no LLM
    mode: Literal["ai", "links"] = "ai"
    max_pages: int = Field(default=30, ge=1, le=200)
    max_steps: int = Field(default=40, ge=1, le=300)  # ai mode
    max_minutes: int = Field(default=10, ge=1, le=60)  # ai mode
    replace: bool = False  # start fresh: drop private actions found by earlier runs
    # ai mode only: also fill forms with test values and submit them, to find private writes.
    # Every write is held back (not sent, to any domain) and answered with a fake 200 {}.
    submit_forms: bool = False

    @field_validator("product_url")
    @classmethod
    def _product_url(cls, value: str) -> str:
        return normalize_url(value)

    @model_validator(mode="after")
    def _submit_needs_ai(self) -> StartExplore:
        if self.submit_forms and self.mode != "ai":
            raise ValueError("submit_forms needs the AI-guided mode (mode: ai)")
        return self


def start_url(session: dict[str, Any], product_url: str) -> str:
    """Where the signed-in app lives: the Origin (or Referer) of the request the user copied,
    e.g. https://app.acme.com. Falls back to the product URL."""
    domain = registrable_domain(product_url)
    context = session.get("context_headers") or {}
    for value in (context.get("origin"), context.get("referer")):
        if value and in_domain(value, domain):
            parts = urlsplit(value)
            return f"{parts.scheme}://{parts.netloc}/"
    return product_url


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def explore_with_session(
    body: StartExplore,
    background: BackgroundTasks,
    runs: Runs,
    catalog: Catalog,
    captures: Captures,
    describe: Describe,
    connections: Annotated[ConnectionService, Depends(get_connections)],
    explore: Annotated[Any, Depends(get_explore)],
    ai_explore: Annotated[Any, Depends(get_ai_explore)],
    llm: Annotated[LLM | None, Depends(get_llm)],
) -> DiscoveryRun:
    """Headless browser with the connected session: explores the app and records the calls."""
    session = connections.vault.get(product_slug(product_name(body.product_url))).get("session")
    if not session:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "connect a browser session first (Connect your account > browser login)"
        )
    start, cookies = start_url(session, body.product_url), session.get("cookies", {})
    user_agent = (session.get("context_headers") or {}).get("user-agent")

    def record_links(emit: Any) -> list[dict[str, Any]]:
        entries, _, _ = explore([start], cookies, user_agent, body.max_pages, emit)
        return entries

    def record_ai(emit: Any) -> list[dict[str, Any]]:
        limits = Limits(max_steps=body.max_steps, max_pages=body.max_pages, max_seconds=body.max_minutes * 60)
        if llm is None:
            emit("explore", "no LLM key (OPENAI_API_KEY): exploring with rules (tabs and menus too, no LLM)")
            decide = rules_decider(body.submit_forms)
        else:
            emit("explore", f"AI exploration with {llm.name}")
            decide = llm_decider(llm, body.submit_forms)
        return ai_explore(start, cookies, user_agent, limits, decide, emit, submit_forms=body.submit_forms).entries

    origin = ("ai-explore-submit" if body.submit_forms else "ai-explore") if body.mode == "ai" else "explore"
    run = await runs.create(body.product_url, [], kind="private", origin=origin)
    record = record_ai if body.mode == "ai" else record_links
    background.add_task(run_private_discovery, run.id, runs, catalog, captures, record, origin, describe, body.replace)
    return run


@router.post("/har", status_code=status.HTTP_202_ACCEPTED)
async def upload_har(
    request: Request,
    background: BackgroundTasks,
    runs: Runs,
    catalog: Catalog,
    captures: Captures,
    describe: Describe,
    product_url: Annotated[str, Query(max_length=2048)],
    replace: bool = False,
) -> DiscoveryRun:
    """Body: a HAR file (DevTools > Network > Save all as HAR). Read in memory, never stored."""
    try:
        product_url = normalize_url(product_url)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
    size, chunks = 0, []
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_HAR_BYTES:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "HAR file is larger than 50 MB")
        chunks.append(chunk)
    try:
        entries = load_har(b"".join(chunks))
    except CaptureError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None

    def record(emit: Any) -> list[dict[str, Any]]:
        emit("har", f"HAR file with {len(entries)} calls")
        return entries

    run = await runs.create(product_url, [], kind="private", origin="har")
    background.add_task(run_private_discovery, run.id, runs, catalog, captures, record, "har", describe, replace)
    return run
