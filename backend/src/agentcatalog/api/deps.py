"""FastAPI dependencies. Tests replace them with `app.dependency_overrides`."""

from __future__ import annotations

from fastapi import Request

from agentcatalog.agent.chat import ChatService
from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.connections.browser_login import BrowserLogin
from agentcatalog.connections.service import ConnectionService
from agentcatalog.discovery.describe import DescribeFn, default_describe
from agentcatalog.discovery.evidence import CaptureRepository
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.runs import DiscoveryRunRepository
from agentcatalog.discovery.service import DiscoverFn
from agentcatalog.llm import LLM, ChatLLM, default_chat_llm, default_llm
from agentcatalog.replay.service import ReplayService
from agentcatalog.verify.openapi_diff import fetch_official
from agentcatalog.verify.service import FetchFn, VerificationRepository


def get_catalog_repo(request: Request) -> CatalogRepository:
    return request.app.state.catalog


def get_run_repo(request: Request) -> DiscoveryRunRepository:
    return request.app.state.runs


def get_discover() -> DiscoverFn:
    return discover_public


def get_verification_repo(request: Request) -> VerificationRepository:
    return request.app.state.verifications


def get_fetch_official() -> FetchFn:
    return fetch_official


def get_captures(request: Request) -> CaptureRepository:
    return request.app.state.captures


def get_describe() -> DescribeFn:
    return default_describe


def get_explore():
    """The headless auto-explore (Playwright). Tests replace it with a fake."""
    from agentcatalog.discovery.recorder import explore_with_session

    return explore_with_session


def get_ai_explore():
    """The LLM-guided explorer (Playwright). Tests replace it with a fake."""
    from agentcatalog.discovery.ai_explorer import ai_explore_with_session

    return ai_explore_with_session


def get_llm() -> LLM | None:
    return default_llm()


def get_connections(request: Request) -> ConnectionService:
    return request.app.state.connections


def get_browser_login(request: Request) -> BrowserLogin:
    return request.app.state.browser_login


def get_replays(request: Request) -> ReplayService:
    return request.app.state.replays


def get_chats(request: Request) -> ChatService:
    return request.app.state.chats


def get_chat_llm() -> ChatLLM | None:
    return default_chat_llm()
