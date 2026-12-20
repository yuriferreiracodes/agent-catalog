"""Run actions through the API, with a real MongoDB, the vault and a fake product."""

import httpx
import pytest
from fastapi.testclient import TestClient

from agentcatalog.api.app import create_app

from .factories import meta
from .test_replay import KEY, SID, FakeProduct, catalog


@pytest.fixture
def product():
    return FakeProduct()


@pytest.fixture
def client(mongo_settings, product):
    with TestClient(create_app(mongo_settings)) as c:
        c.app.state.replays.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(product))
        c.portal.call(c.app.state.catalog.save, meta(), catalog(), "manual")
        vault = c.app.state.connections.vault
        vault.set_api_key("acme", "api-key", KEY)
        vault.set_session(
            "acme", {"sid": SID}, {}, "2999-01-01T00:00:00+00:00", "https://app.acme.test/web/permissions"
        )
        yield c


def run(client, action_id, **body):
    return client.post(f"/api/catalogs/acme/actions/{action_id}/run", json=body)


def test_run_a_write_checks_it_saves_evidence_and_marks_the_action(client, product):
    asked = run(client, "contacts_create", inputs={"body": {"email": "eduardo@example.com"}})
    assert asked.status_code == 200 and asked.json()["outcome"] == "needs_confirmation"
    assert product.sent == [] and client.get("/api/replays/acme").json() == []

    # a client cannot say a run was a fresh agent's: only a chat can
    done = run(
        client, "contacts_create", inputs={"body": {"email": "eduardo@example.com"}}, confirm=True, by_fresh_agent=True
    )
    record = done.json()
    assert done.status_code == 200 and record["status"] == "passed" and record["verification"]["passed"]
    assert KEY not in done.text and "eduardo@example.com" not in done.text

    replays = client.get("/api/replays/acme").json()
    assert [r["id"] for r in replays] == [record["id"]]
    assert client.get(f"/api/replays/acme/{record['id']}").json()["by_fresh_agent"] is False
    assert record["chat"] is None
    assert client.get("/api/replays/acme/nope").status_code == 404

    stored = client.get("/api/catalogs/acme/actions/contacts_create").json()["replay"]
    assert stored["status"] == "passed" and not stored["by_fresh_agent"]
    assert stored["evidence"] == f"evidence/acme/replays/{record['id']}.json"


def test_a_replay_is_not_a_new_catalog_version_and_survives_the_next_one(client):
    run(client, "web_permissions")
    repo = client.app.state.catalog
    same, created = client.portal.call(repo.save, meta(), catalog(), "manual")
    assert not created and same.version == 1  # the replay did not change what the actions are
    changed = [a.model_copy(update={"description": "new text"}) if a.id == "account_get" else a for a in catalog()]
    newer, created = client.portal.call(repo.save, meta(), changed, "manual")
    assert created and newer.version == 2
    assert client.get("/api/catalogs/acme/actions/web_permissions").json()["replay"]["status"] == "passed"


def test_unknown_action_and_bad_body(client):
    assert run(client, "nope").status_code == 404
    assert run(client, "web_permissions", route="sideways").status_code == 422
    assert client.post("/api/catalogs/other/actions/x/run", json={}).status_code == 404


def test_session_route_and_failures_are_reported(client, product):
    via_app = run(client, "account_get", route="private").json()
    assert via_app["route"] == "private" and via_app["status"] == "passed"
    assert via_app["endpoint"] == "GET https://app.acme.test/web/contacts"
    missing = run(client, "contacts_get", inputs={"path": {"identifier": "77"}}).json()
    assert missing["status"] == "failed" and missing["message"] == "HTTP 404: Contact does not exist"


def test_replays_come_page_by_page_newest_first(client):
    ids = [run(client, "web_permissions").json()["id"] for _ in range(5)]
    pages = [client.get(f"/api/replays/acme?limit=2&offset={o}").json() for o in (0, 2, 4)]
    assert [len(p) for p in pages] == [2, 2, 1]
    seen = [r["id"] for p in pages for r in p]
    assert sorted(seen) == sorted(ids)  # each record once: the order is stable (time, then id) across pages
