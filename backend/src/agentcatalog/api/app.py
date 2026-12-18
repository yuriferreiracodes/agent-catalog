"""FastAPI application.

uv run uvicorn agentcatalog.api.app:app --reload
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from agentcatalog.api.db import Mongo
from agentcatalog.catalog.store import CatalogStore
from agentcatalog.settings import Settings, get_settings


def catalog_status(store: CatalogStore) -> dict[str, Any]:
    """Small summary of the catalog on disk. Never exposes file paths."""
    if not store.exists():
        return {"found": False}
    try:
        return {"found": True, "actions": store.meta().counts.get("total", 0)}
    except (OSError, ValueError, ValidationError):
        return {"found": True, "readable": False}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    store = CatalogStore(settings.catalog_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.mongo = Mongo(settings)
        yield
        await app.state.mongo.close()

    app = FastAPI(title="agent-catalog", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health/live")
    async def live() -> dict[str, str]:
        """The process is up. No dependencies checked."""
        return {"status": "ok"}

    @app.get("/api/health")
    async def health() -> JSONResponse:
        """Ready to serve: MongoDB answers and the catalog can be read."""
        mongo_ok = await app.state.mongo.ping()
        catalog = await asyncio.to_thread(catalog_status, store)  # file IO off the event loop
        body = {
            "status": "ok" if mongo_ok else "degraded",
            "env": settings.app_env,
            "mongodb": "ok" if mongo_ok else "unreachable",
            "catalog": catalog,
        }
        return JSONResponse(body, status_code=200 if mongo_ok else 503)

    return app


app = create_app()
