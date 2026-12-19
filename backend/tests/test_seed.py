"""First start: an empty database gets the committed catalog and evidence; a database with data does not."""

import json

from fastapi.testclient import TestClient

from agentcatalog.api.app import create_app
from agentcatalog.catalog.store import CatalogStore

from .factories import contact_actions, meta

REPLAY = {
    "id": "20260101-000000.abc123.contacts_get",
    "product": "acme",
    "catalog_version": 1,
    "action_id": "contacts_get",
    "action_name": "contacts get",
    "visibility": "public",
    "effect": "read",
    "route": "public",
    "endpoint": "GET https://api.acme.test/v3/contacts/1",
    "by_fresh_agent": True,
    "started_at": "2026-01-01T00:00:00+00:00",
    "duration_ms": 12,
    "outcome": "ok",
    "message": "HTTP 200",
    "sent": True,
    "status": "passed",
    "redacted": True,
}


def committed_repo(tmp_path):
    """The files a clone has: catalog/<product>/ and evidence/<product>/."""
    catalog_dir, evidence_dir = tmp_path / "catalog", tmp_path / "evidence"
    store = CatalogStore(catalog_dir / "acme")
    store.save(meta(), contact_actions())
    (store.dir / "verification").mkdir()
    (store.dir / "verification" / "report.json").write_text(json.dumps({"ok": True, "summary": {"exact": 3}}))
    for kind, name, body in [("captures", "web_permissions", {"redacted": True}), ("replays", REPLAY["id"], REPLAY)]:
        (evidence_dir / "acme" / kind).mkdir(parents=True, exist_ok=True)
        (evidence_dir / "acme" / kind / f"{name}.json").write_text(json.dumps(body))
    return catalog_dir, evidence_dir


def test_an_empty_database_gets_the_committed_catalog_and_evidence(mongo_settings, tmp_path):
    catalog_dir, evidence_dir = committed_repo(tmp_path)
    settings = mongo_settings.model_copy(
        update={"catalog_dir": catalog_dir, "evidence_dir": evidence_dir, "seed_catalog": True}
    )
    with TestClient(create_app(settings)) as client:
        versions = client.get("/api/catalogs").json()
        assert [(v["product"], v["version"], v["source"]) for v in versions] == [("acme", 1, "import")]
        assert len(client.get("/api/catalogs/acme/actions").json()) == 3
        assert client.get(f"/api/replays/acme/{REPLAY['id']}").json()["status"] == "passed"
        verification = client.get("/api/catalogs/acme/verifications/latest").json()
        assert verification["summary"] == {"exact": 3}
        assert verification["created_at"] == meta().generated_at  # the committed report's time, not "just now"
        captures = client.portal.call(client.app.state.captures.get, "acme", ["web_permissions"])
        assert captures == {"web_permissions": {"redacted": True}}

    # the user's own data wins: a second start with changed files imports nothing
    store = CatalogStore(catalog_dir / "acme")
    store.save(meta(), contact_actions()[:1])
    with TestClient(create_app(settings)) as client:
        assert [v["version"] for v in client.get("/api/catalogs/acme/versions").json()] == [1]


def test_seeding_is_off_unless_asked(mongo_settings, tmp_path):
    catalog_dir, evidence_dir = committed_repo(tmp_path)
    settings = mongo_settings.model_copy(update={"catalog_dir": catalog_dir, "evidence_dir": evidence_dir})
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/catalogs").json() == []
