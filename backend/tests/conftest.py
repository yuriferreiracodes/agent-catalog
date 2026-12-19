import os
import uuid

import pytest
from pymongo import MongoClient

from agentcatalog.api.db import Mongo
from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def _secrets_in_tmp(tmp_path, monkeypatch):
    """Never write a vault or key file into the repo; never read the developer's real keys."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setattr("agentcatalog.connections.service.dotenv_values", lambda path: {})
    for name in [n for n in os.environ if n.endswith("_API_KEY")]:
        monkeypatch.delenv(name)
    # an empty value wins over the developer's .env: unit tests never call a real LLM
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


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


def _skip_or_fail(reason: str) -> None:
    if os.environ.get("REQUIRE_MONGO") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture
def mongo_settings(tmp_path):
    """Settings pointing to a fresh, throw-away MongoDB database (dropped after the test)."""
    settings = Settings(mongodb_db=f"test_{uuid.uuid4().hex[:12]}", catalog_dir=tmp_path)
    client = MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=2000)
    try:
        client.admin.command("ping")
    except Exception:
        client.close()
        _skip_or_fail(f"MongoDB not reachable at {settings.mongodb_url}")
    yield settings
    client.drop_database(settings.mongodb_db)
    client.close()
