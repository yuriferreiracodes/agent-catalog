"""MongoDB connection (one async client for the whole app)."""

from __future__ import annotations

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.settings import Settings


class Mongo:
    def __init__(self, settings: Settings):
        self.client: AsyncMongoClient = AsyncMongoClient(settings.mongodb_url, serverSelectionTimeoutMS=2000)
        self.db: AsyncDatabase = self.client[settings.mongodb_db]

    async def ping(self) -> bool:
        try:
            await self.client.admin.command("ping")
            return True
        except Exception:  # any connection problem means "not ready"
            return False

    async def close(self) -> None:
        await self.client.close()
