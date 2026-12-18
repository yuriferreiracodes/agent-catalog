import os
import uuid

import pytest

from agentcatalog.api.db import Mongo
from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.settings import Settings


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def repo():
    """A repository on a fresh, throw-away database.

    Needs a MongoDB (MONGODB_URL, default localhost). Skipped when there is none,
    unless REQUIRE_MONGO=1 (set in CI), where a missing MongoDB is a failure.
    """
    settings = Settings(mongodb_db=f"test_{uuid.uuid4().hex[:12]}")
    mongo = Mongo(settings)
    if not await mongo.ping():
        await mongo.close()
        if os.environ.get("REQUIRE_MONGO") == "1":
            pytest.fail(f"MongoDB not reachable at {settings.mongodb_url}")
        pytest.skip("MongoDB not reachable")
    repository = CatalogRepository(mongo.db)
    await repository.ensure_indexes()
    yield repository
    await mongo.client.drop_database(settings.mongodb_db)
    await mongo.close()
