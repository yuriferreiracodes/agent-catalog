from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from agentcatalog.api import app as app_module
from agentcatalog.catalog.model import CatalogMeta
from agentcatalog.catalog.store import CatalogStore
from agentcatalog.settings import Settings


class FakeMongo:
    """Health tests do not need a database: collections accept index creation only."""

    def __init__(self, ok: bool):
        self.ok = ok
        self.db = MagicMock()
        self.db.__getitem__.return_value.create_index = AsyncMock()

    async def ping(self) -> bool:
        return self.ok

    async def close(self) -> None:
        pass


@pytest.fixture
def catalog_dir(tmp_path: Path) -> Path:
    meta = CatalogMeta(product="Demo", product_url="https://x", generated_at="now")
    CatalogStore.for_product("Demo", root=tmp_path).save(meta, [])
    return tmp_path


def client(mongo_ok: bool, catalog_dir: Path, monkeypatch) -> TestClient:
    monkeypatch.setattr(app_module, "Mongo", lambda settings: FakeMongo(mongo_ok))
    return TestClient(app_module.create_app(Settings(catalog_dir=catalog_dir)))


def test_live_does_not_need_mongo(catalog_dir, monkeypatch):
    with client(False, catalog_dir, monkeypatch) as c:
        assert c.get("/api/health/live").json() == {"status": "ok"}


def test_health_ok_when_mongo_answers(catalog_dir, monkeypatch):
    with client(True, catalog_dir, monkeypatch) as c:
        r = c.get("/api/health")
    assert r.status_code == 200
    assert r.json()["mongodb"] == "ok"
    assert r.json()["catalog"] == {"products": {"demo": 0}}


def test_health_503_when_mongo_is_down(catalog_dir, monkeypatch):
    with client(False, catalog_dir, monkeypatch) as c:
        r = c.get("/api/health")
    assert r.status_code == 503
    assert r.json()["status"] == "degraded"


def test_health_does_not_leak_paths_and_survives_a_broken_catalog(tmp_path, monkeypatch):
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "catalog.json").write_text("{not json")
    with client(True, tmp_path, monkeypatch) as c:
        body = c.get("/api/health").json()
    assert body["catalog"] == {"products": {"broken": "unreadable"}}
    assert str(tmp_path) not in str(body)


def test_env_example_has_no_comment_after_a_value():
    """Docker Compose's env_file keeps `# ...` after a value as part of it (LLM_MODEL became "# default ...")."""
    from agentcatalog.settings import REPO_ROOT

    lines = (REPO_ROOT / ".env.example").read_text().splitlines()
    bad = [line for line in lines if not line.startswith("#") and "=" in line and "#" in line.split("=", 1)[1]]
    assert bad == []
