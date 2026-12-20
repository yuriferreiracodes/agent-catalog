"""FastAPI application.

uv run uvicorn agentcatalog.api.app:app --reload
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from agentcatalog.agent.chat import ChatRepository, ChatService
from agentcatalog.api.db import Mongo
from agentcatalog.api.routes import catalog, chat, connections, discovery, private_discovery, replays
from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.catalog.store import CatalogStore, product_dirs
from agentcatalog.connections.browser_login import BrowserLogin
from agentcatalog.connections.secrets import SecretVault, install_log_redaction
from agentcatalog.connections.service import ConnectionService, credentials_for, default_client
from agentcatalog.discovery.evidence import CaptureRepository
from agentcatalog.discovery.runs import DiscoveryRunRepository
from agentcatalog.replay.service import ReplayRepository, ReplayService
from agentcatalog.seed import seed_if_empty
from agentcatalog.settings import Settings, get_settings
from agentcatalog.verify.service import VerificationRepository

log = logging.getLogger(__name__)


def catalog_status(root: Path) -> dict[str, Any]:
    """Actions per product on disk, e.g. {"brevo": 324}. Never exposes file paths."""
    products: dict[str, int | str] = {}
    for directory in product_dirs(root):
        try:
            products[directory.name] = CatalogStore(directory).meta().counts.get("total", 0)
        except (OSError, ValueError, ValidationError):
            products[directory.name] = "unreadable"
    return {"products": products}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        mongo = Mongo(settings)
        app.state.mongo = mongo
        app.state.catalog = CatalogRepository(mongo.db)
        app.state.runs = DiscoveryRunRepository(mongo.db)
        app.state.verifications = VerificationRepository(mongo.db)
        app.state.captures = CaptureRepository(mongo.db)
        vault = SecretVault(settings.data_dir, settings.secret_key.get_secret_value() if settings.secret_key else None)
        app.state.connections = ConnectionService(mongo.db, app.state.catalog, vault)
        app.state.browser_login = BrowserLogin(app.state.connections, settings.browser_viewer_url)
        app.state.replays = ReplayService(
            app.state.catalog,
            ReplayRepository(mongo.db),
            lambda product: credentials_for(vault, product),
            default_client,
        )
        app.state.chats = ChatService(app.state.catalog, app.state.replays, ChatRepository(mongo.db))
        install_log_redaction()
        if await mongo.ping():
            await app.state.catalog.ensure_indexes()
            await app.state.runs.ensure_indexes()
            await app.state.verifications.ensure_indexes()
            await app.state.captures.ensure_indexes()
            await app.state.replays.replays.ensure_indexes()
            await app.state.chats.chats.ensure_indexes()
            if settings.seed_catalog:
                await seed_if_empty(
                    settings.catalog_dir,
                    settings.evidence_dir,
                    app.state.catalog,
                    app.state.captures,
                    app.state.replays.replays,
                    app.state.verifications,
                )
        else:
            log.warning("MongoDB not reachable at startup; /api/health will report it")
        yield
        app.state.browser_login.cancel()
        await mongo.close()

    app = FastAPI(title="agent-catalog", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(discovery.router)
    app.include_router(private_discovery.router)
    app.include_router(catalog.router)
    app.include_router(connections.router)
    app.include_router(replays.router)
    app.include_router(chat.router)

    @app.get("/api/health/live")
    async def live() -> dict[str, str]:
        """The process is up. No dependencies checked."""
        return {"status": "ok"}

    @app.get("/api/health")
    async def health() -> JSONResponse:
        """Ready to serve: MongoDB answers and the catalog can be read."""
        mongo_ok = await app.state.mongo.ping()
        catalog = await asyncio.to_thread(catalog_status, settings.catalog_dir)  # file IO off the event loop
        body = {
            "status": "ok" if mongo_ok else "degraded",
            "env": settings.app_env,
            "mongodb": "ok" if mongo_ok else "unreachable",
            "catalog": catalog,
        }
        return JSONResponse(body, status_code=200 if mongo_ok else 503)

    return app


app = create_app()
