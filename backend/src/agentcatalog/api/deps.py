"""FastAPI dependencies. Tests replace them with `app.dependency_overrides`."""

from __future__ import annotations

from fastapi import Request

from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.runs import DiscoveryRunRepository
from agentcatalog.discovery.service import DiscoverFn


def get_catalog_repo(request: Request) -> CatalogRepository:
    return request.app.state.catalog


def get_run_repo(request: Request) -> DiscoveryRunRepository:
    return request.app.state.runs


def get_discover() -> DiscoverFn:
    return discover_public
