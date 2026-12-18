from fastapi.testclient import TestClient

from agentcatalog.api import app as app_module


class FakeMongo:
    def __init__(self, ok: bool):
        self.ok = ok

    async def ping(self) -> bool:
        return self.ok

    async def close(self) -> None:
        pass


def client(mongo_ok: bool, monkeypatch) -> TestClient:
    monkeypatch.setattr(app_module, "Mongo", lambda settings: FakeMongo(mongo_ok))
    return TestClient(app_module.create_app())


def test_live_does_not_need_mongo(monkeypatch):
    with client(False, monkeypatch) as c:
        assert c.get("/api/health/live").json() == {"status": "ok"}


def test_health_ok_when_mongo_answers(monkeypatch):
    with client(True, monkeypatch) as c:
        r = c.get("/api/health")
    assert r.status_code == 200
    assert r.json()["mongodb"] == "ok"
    assert r.json()["catalog"]["found"] is True


def test_health_503_when_mongo_is_down(monkeypatch):
    with client(False, monkeypatch) as c:
        r = c.get("/api/health")
    assert r.status_code == 503
    assert r.json()["status"] == "degraded"
