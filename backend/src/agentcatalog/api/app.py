"""FastAPI application.

uv run uvicorn agentcatalog.api.app:app --reload
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from agentcatalog.api.db import Mongo
from agentcatalog.catalog.store import CatalogStore
from agentcatalog.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.mongo = Mongo(get_settings())
    yield
    await app.state.mongo.close()


def create_app() -> FastAPI:
    settings = get_settings()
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
        """Ready to serve: MongoDB answers and the catalog folder can be read."""
        mongo_ok = await app.state.mongo.ping()
        store = CatalogStore()
        catalog = {"path": str(store.dir), "found": store.exists()}
        if catalog["found"]:
            catalog["actions"] = store.meta().counts.get("total", 0)
        body = {
            "status": "ok" if mongo_ok else "degraded",
            "env": settings.app_env,
            "mongodb": "ok" if mongo_ok else "unreachable",
            "catalog": catalog,
        }
        return JSONResponse(body, status_code=200 if mongo_ok else 503)

    return app


app = create_app()
