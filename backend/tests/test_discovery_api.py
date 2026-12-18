"""The discovery API end to end, with a real MongoDB and a fake discovery (no network)."""

import pytest
from fastapi.testclient import TestClient

from agentcatalog.api.app import create_app
from agentcatalog.api.deps import get_discover

from .factories import action, contact_actions, meta


def fake_discover(product_url, spec_urls=None, emit=lambda *a, **k: None):
    emit("spec", "Found OpenAPI 3.1.0 spec with 3 operations: https://acme.test/spec.json")
    emit("skipped", "GET /weird: cannot read")
    return meta("Acme"), contact_actions()


def broken_discover(product_url, spec_urls=None, emit=lambda *a, **k: None):
    raise RuntimeError("docs site is down")


def empty_discover(product_url, spec_urls=None, emit=lambda *a, **k: None):
    return meta("Acme"), []


@pytest.fixture
def api(mongo_settings):
    def make(discover=fake_discover):
        app = create_app(mongo_settings)
        app.dependency_overrides[get_discover] = lambda: discover
        return TestClient(app)

    return make


def start(client, **body):
    r = client.post("/api/discoveries", json={"product_url": "acme.test", **body})
    assert r.status_code == 202, r.text
    # TestClient runs background tasks before it returns, so the run is finished here
    return client.get(f"/api/discoveries/{r.json()['id']}").json()


def test_discovery_saves_actions_in_mongodb(api):
    with api() as client:
        run = start(client)
        assert run["status"] == "succeeded", run
        assert run["product_url"] == "https://acme.test"
        assert run["result"] == {
            "product": "acme",
            "version": 1,
            "new_version": True,
            "counts": {"total": 3, "public": 3},
            "skipped_operations": 1,
        }
        assert [e["stage"] for e in run["events"]] == ["spec", "skipped", "saved"]

        catalogs = client.get("/api/catalogs").json()
        assert [(c["product"], c["version"]) for c in catalogs] == [("acme", 1)]
        ids = [a["id"] for a in client.get("/api/catalogs/acme/actions").json()]
        assert ids == ["contacts_create", "contacts_delete", "contacts_get"]
        detail = client.get("/api/catalogs/acme/actions/contacts_create").json()
        assert detail["request_body"]["required"] is True


def test_running_again_without_changes_keeps_the_version(api):
    with api() as client:
        start(client)
        run = start(client)
        assert run["result"]["version"] == 1 and run["result"]["new_version"] is False
        assert len(client.get("/api/discoveries").json()) == 2


def test_manual_spec_urls_reach_discovery(api):
    seen = {}

    def spy(product_url, spec_urls=None, emit=None):
        seen["spec_urls"] = spec_urls
        return fake_discover(product_url, spec_urls)

    with api(spy) as client:
        start(client, spec_urls=["developers.acme.test/openapi.json"])
    assert seen["spec_urls"] == ["https://developers.acme.test/openapi.json"]


def test_private_actions_survive_a_new_public_discovery(api, mongo_settings):
    private = action("web_stats", "GET", "/api/stats", visibility="private", auth=["session"])

    def with_private(product_url, spec_urls=None, emit=None):
        return meta("Acme"), contact_actions()

    with api(with_private) as client:
        start(client)
        repo = client.app.state.catalog
        _, actions = client.portal.call(repo.load_all, "acme")
        client.portal.call(repo.save, meta("Acme"), actions + [private], "manual")
        run = start(client)
        assert run["result"]["counts"] == {"total": 4, "public": 3, "private": 1}


@pytest.mark.parametrize(
    "discover, error",
    [(broken_discover, "RuntimeError: docs site is down"), (empty_discover, "no public actions found")],
)
def test_failures_end_up_on_the_run(api, discover, error):
    with api(discover) as client:
        run = start(client)
    assert run["status"] == "failed"
    assert error in run["error"]
    assert run["events"][-1]["stage"] == "error"


def test_bad_input_and_unknown_ids(api):
    with api() as client:
        assert client.post("/api/discoveries", json={"product_url": "ftp://acme.test"}).status_code == 422
        assert client.get("/api/discoveries/nope").status_code == 404
        assert client.get("/api/catalogs/nope/actions").status_code == 404
        start(client)
        assert client.get("/api/catalogs/acme/actions/nope").status_code == 404
