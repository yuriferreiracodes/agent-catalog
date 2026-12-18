"""FastAPI dependencies. Tests replace them with `app.dependency_overrides`."""

from __future__ import annotations

from fastapi import Request

from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.connections.service import ConnectionService
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.runs import DiscoveryRunRepository
from agentcatalog.discovery.service import DiscoverFn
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


def get_connections(request: Request) -> ConnectionService:
    return request.app.state.connections
