"""The discovery API end to end, with a real MongoDB and a fake discovery (no network)."""

import pytest
from fastapi.testclient import TestClient

from agentcatalog.api.app import create_app
from agentcatalog.api.deps import get_discover, get_fetch_official
from agentcatalog.catalog.model import Source
from agentcatalog.discovery.openapi_extract import merge_public
from agentcatalog.discovery.spec_finder import FoundSpec

from .factories import action, meta
from .test_verify_catches_mismatches import SPEC

SPEC_URL = "https://acme.test/spec.json"


def official_actions():
    actions, _ = merge_public([FoundSpec(url=SPEC_URL, document=SPEC, found_via="test")])
    return actions


def acme_meta():
    return meta("Acme").model_copy(update={"spec_sources": [SPEC_URL]})


def fake_discover(product_url, spec_urls=None, emit=lambda *a, **k: None):
    """Real extraction of a small spec; only the network is fake."""
    emit("spec", f"Found OpenAPI 3.1.0 spec with 4 operations: {SPEC_URL}")
    emit("skipped", "GET /weird: cannot read")
    return acme_meta(), official_actions()


def fake_fetch(urls):
    assert urls == [SPEC_URL]
    return [(SPEC_URL, SPEC)]


def broken_discover(product_url, spec_urls=None, emit=lambda *a, **k: None):
    raise RuntimeError("docs site is down")


def empty_discover(product_url, spec_urls=None, emit=lambda *a, **k: None):
    return acme_meta(), []


@pytest.fixture
def api(mongo_settings):
    def make(discover=fake_discover):
        app = create_app(mongo_settings)
        app.dependency_overrides[get_discover] = lambda: discover
        app.dependency_overrides[get_fetch_official] = lambda: fake_fetch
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
            "counts": {"total": 4, "public": 4},
            "skipped_operations": 1,
            "verification_ok": True,
            "coverage_percent": 100.0,
            "private_found": None,
            "same_as_public": None,
            "noise_skipped": None,
            "named_by": None,
        }
        assert [e["stage"] for e in run["events"]] == ["spec", "skipped", "saved", "verify", "verified"]

        catalogs = client.get("/api/catalogs").json()
        assert [(c["product"], c["version"]) for c in catalogs] == [("acme", 1)]
        ids = [a["id"] for a in client.get("/api/catalogs/acme/actions").json()]
        assert ids == ["create_contact", "delete_contact", "get_contacts", "get_folders"]
        detail = client.get("/api/catalogs/acme/actions/create_contact").json()
        assert detail["request_body"]["required"] is True
        latest = client.get("/api/catalogs/acme/verifications/latest").json()
        assert latest["ok"] is True and latest["version"] == 1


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
        return acme_meta(), official_actions()

    with api(with_private) as client:
        start(client)
        repo = client.app.state.catalog
        _, actions = client.portal.call(repo.load_all, "acme")
        client.portal.call(repo.save, acme_meta(), actions + [private], "manual")
        run = start(client)
        assert run["result"]["counts"] == {"total": 5, "public": 4, "private": 1}
        # private actions are not compared with the public spec
        assert run["result"]["verification_ok"] is True
        # the spec has no session login, but the private action needs one: it stays in the catalog
        latest, _ = client.portal.call(repo.load_all, "acme")
        assert "session" in {m.id for m in latest.meta.auth_methods}


def test_both_actions_stay_both_after_a_new_public_discovery(api):
    with api() as client:
        start(client)
        repo = client.app.state.catalog
        _, actions = client.portal.call(repo.load_all, "acme")
        first = actions[0]
        both = first.model_copy(
            update={
                "visibility": "both",
                "sources": [*first.sources, Source(kind="capture", ref="evidence/acme/captures/web_list.json")],
                "replay_hints": {
                    "calls_seen": 3,
                    "same_as": first.id,
                    "private_endpoint": {"base_url": "https://app.acme.test", "path": "/web/list"},
                },
            }
        )
        client.portal.call(repo.save, acme_meta(), [both, *actions[1:]], "manual")
        run = start(client)  # the spec alone knows nothing about the web app
        assert run["result"]["counts"] == {"total": 4, "public": 3, "both": 1}
        kept = client.get(f"/api/catalogs/acme/actions/{first.id}").json()
        assert kept["replay_hints"]["private_endpoint"] == {"base_url": "https://app.acme.test", "path": "/web/list"}
        assert [s["kind"] for s in kept["sources"]] == ["openapi", "capture"]
        again = start(client)
        assert again["result"]["new_version"] is False  # stable: no new version for the same content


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


def test_verification_api_and_failures(api):
    with api() as client:
        assert client.get("/api/catalogs/acme/verifications/latest").status_code == 404
        assert client.post("/api/catalogs/acme/verifications").status_code == 404
        start(client)
        report = client.post("/api/catalogs/acme/verifications").json()
        assert report["summary"]["coverage_percent"] == 100.0
        assert set(report["by_category"]) == {"contacts", "folders"}


def test_verification_problem_does_not_fail_the_run(api):
    def offline(urls):
        raise ConnectionError("docs site is down")

    with api() as client:
        client.app.dependency_overrides[get_fetch_official] = lambda: offline
        run = start(client)
    assert run["status"] == "succeeded"
    assert run["result"]["verification_ok"] is None
    assert "could not run" in run["events"][-1]["message"]
