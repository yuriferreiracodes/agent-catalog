"""Private discovery through the API, with a real MongoDB: HAR upload and auto-explore."""

import json

import pytest
from fastapi.testclient import TestClient

from agentcatalog.api.app import create_app
from agentcatalog.api.deps import get_ai_explore, get_describe, get_explore, get_llm
from agentcatalog.discovery.ai_explorer import Exploration
from agentcatalog.discovery.describe import describe_with_rules
from agentcatalog.discovery.evidence import capture_ids

from .factories import action, contact_actions, meta
from .har import acme_app, entry

URL = "https://acme.test"


def fake_explore(calls):
    def explore(start_urls, cookies, user_agent, max_pages, emit):
        calls.append({"start": start_urls, "cookies": cookies, "ua": user_agent, "max_pages": max_pages})
        emit("explore", "page 1/1: /")
        return acme_app(), 1, 1

    return explore


def fake_ai_explore(calls):
    def explore(start_url, cookies, user_agent, limits, decide, emit, submit_forms=False):
        calls.append({"ai": start_url, "limits": limits, "decide": decide, "submit_forms": submit_forms})
        emit("step", "step 1: click 'Lists' on /: +3 calls, 2 new endpoints")
        return Exploration(entries=acme_app(), stop_reason="test")

    return explore


class FakeLLM:
    name = "fake:llm"

    def structured(self, system, user, schema, schema_name):
        raise AssertionError("the fake explorer never calls the LLM")


@pytest.fixture
def client(mongo_settings):
    calls: list[dict] = []
    app = create_app(mongo_settings)
    app.dependency_overrides[get_describe] = lambda: describe_with_rules  # never call a real LLM in tests
    app.dependency_overrides[get_explore] = lambda: fake_explore(calls)
    app.dependency_overrides[get_ai_explore] = lambda: fake_ai_explore(calls)
    app.dependency_overrides[get_llm] = lambda: None
    with TestClient(app) as c:
        c.portal.call(c.app.state.catalog.save, meta(), contact_actions(), "manual")
        c.calls = calls
        yield c


def upload(client, har, product_url="acme.test"):
    r = client.post(f"/api/discoveries/private/har?product_url={product_url}", content=json.dumps(har))
    return r


def finished(client, response):
    assert response.status_code == 202, response.text
    return client.get(f"/api/discoveries/{response.json()['id']}").json()


def test_har_upload_adds_private_actions_and_captures(client):
    run = finished(client, upload(client, {"log": {"entries": acme_app()}}))
    assert run["status"] == "succeeded", run
    assert run["kind"] == "private" and run["origin"] == "har"
    assert run["result"]["counts"] == {"total": 6, "public": 2, "both": 1, "private": 3}
    assert run["result"]["private_found"] == 4 and run["result"]["noise_skipped"] == 1
    assert run["result"]["named_by"] == "rules"
    stages = [e["stage"] for e in run["events"]]
    assert stages == ["har", "recorded", "filter", "group", "describe", "noise", "actions", "saved"]

    private = client.get("/api/catalogs/acme/actions?visibility=private").json()
    assert {a["id"] for a in private} == {"get_contacts", "list_contacts_lists", "get_stats_overview"}
    both = client.get("/api/catalogs/acme/actions/contacts_create").json()
    assert both["visibility"] == "both" and both["replay_hints"]["private_endpoint"]["path"] == "/api/v1/contacts"
    meta_auth = client.get("/api/catalogs").json()[0]["meta"]["auth_methods"]
    assert "session" in [m["id"] for m in meta_auth]

    _, actions = client.portal.call(client.app.state.catalog.load_all, "acme")
    stored = client.portal.call(client.app.state.captures.get, "acme", capture_ids(actions))
    assert set(stored) == {"get_contacts", "list_contacts_lists", "get_stats_overview", "create_contact"}
    assert "fake-session-cookie" not in json.dumps(stored)


def test_a_second_har_keeps_the_first_private_actions(client):
    finished(client, upload(client, {"log": {"entries": acme_app()}}))
    more = [entry("GET", "https://app.acme.test/api/v1/templates", response=[{"id": 1}])]
    run = finished(client, upload(client, {"log": {"entries": more}}))
    assert run["result"]["counts"]["private"] == 4


def test_start_fresh_drops_earlier_private_actions(client):
    finished(client, upload(client, {"log": {"entries": acme_app()}}))
    more = [entry("GET", "https://app.acme.test/api/v1/templates", response=[{"id": 1}])]
    r = client.post(
        "/api/discoveries/private/har?product_url=acme.test&replace=true",
        content=json.dumps({"log": {"entries": more}}),
    )
    run = finished(client, r)
    assert run["result"]["counts"] == {"total": 4, "public": 3, "private": 1}  # contacts_create is public again
    again = client.get("/api/catalogs/acme/actions/contacts_create").json()
    assert "private_endpoint" not in again["replay_hints"] and [s["kind"] for s in again["sources"]] == ["openapi"]


def test_bad_uploads(client):
    assert upload(client, {"no": "log"}).status_code == 422
    assert upload(client, {"log": {"entries": []}}, product_url="ftp://x").status_code == 422
    run = finished(client, upload(client, {"log": {"entries": [entry("GET", "https://app.acme.test/")]}}))
    assert run["status"] == "failed" and "no business actions" in run["error"]


def test_explore_needs_a_connected_session(client):
    r = client.post("/api/discoveries/private", json={"product_url": URL})
    assert r.status_code == 409 and "connect a browser session" in r.json()["detail"]
    assert client.calls == []


def test_explore_uses_the_session_and_starts_in_the_app(client):
    client.app.state.connections.vault.set_session(
        "acme",
        {"sid": "fake-session-cookie-123456"},
        {},
        "2999-01-01T00:00:00+00:00",
        "https://api.acme.test/me",
        {"origin": "https://app.acme.test", "user-agent": "Mozilla/5.0 test"},
    )
    body = {"product_url": URL, "mode": "links", "max_pages": 7}
    run = finished(client, client.post("/api/discoveries/private", json=body))
    assert run["status"] == "succeeded", run
    assert run["origin"] == "explore" and run["result"]["private_found"] == 4
    assert client.calls == [
        {
            "start": ["https://app.acme.test/"],
            "cookies": {"sid": "fake-session-cookie-123456"},
            "ua": "Mozilla/5.0 test",
            "max_pages": 7,
        }
    ]
    assert "fake-session-cookie" not in json.dumps(run)


def test_private_discovery_for_a_product_without_a_catalog(client):
    har = {"log": {"entries": [entry("GET", "https://app.other.test/api/things", response=[{"id": 1}])]}}
    run = finished(client, upload(client, har, product_url="other.test"))
    assert run["status"] == "succeeded", run
    assert run["result"]["counts"] == {"total": 1, "private": 1}


def test_public_action_ids_are_not_shadowed(client):
    client.portal.call(
        client.app.state.catalog.save, meta(), [*contact_actions(), action("get_contacts", "GET", "/x")], "manual"
    )
    run = finished(client, upload(client, {"log": {"entries": acme_app()}}))
    ids = {a["id"] for a in client.get("/api/catalogs/acme/actions?visibility=private").json()}
    assert run["status"] == "succeeded" and "private_get_contacts" in ids


def connect_session(client):
    client.app.state.connections.vault.set_session(
        "acme",
        {"sid": "fake-session-cookie-123456"},
        {},
        "2999-01-01T00:00:00+00:00",
        "https://api.acme.test/me",
        {"origin": "https://app.acme.test"},
    )


def test_ai_mode_without_an_llm_uses_rules(client):
    connect_session(client)
    run = finished(client, client.post("/api/discoveries/private", json={"product_url": URL}))
    assert run["status"] == "succeeded", run
    assert "exploring with rules" in run["events"][0]["message"]
    assert client.calls[0]["decide"].__qualname__.startswith("rules_decider")


def test_ai_mode_runs_the_llm_explorer_with_limits(client):
    connect_session(client)
    client.app.dependency_overrides[get_llm] = lambda: FakeLLM()
    body = {"product_url": URL, "max_steps": 12, "max_pages": 9, "max_minutes": 2}
    run = finished(client, client.post("/api/discoveries/private", json=body))
    assert run["status"] == "succeeded", run
    assert run["origin"] == "ai-explore" and run["result"]["private_found"] == 4
    call = client.calls[0]
    assert call["ai"] == "https://app.acme.test/"
    assert (call["limits"].max_steps, call["limits"].max_pages, call["limits"].max_seconds) == (12, 9, 120)
    assert [e["message"] for e in run["events"][:2]] == [
        "AI exploration with fake:llm",
        "step 1: click 'Lists' on /: +3 calls, 2 new endpoints",
    ]


def test_submit_forms_is_off_by_default_and_passed_through_when_asked(client):
    connect_session(client)
    client.app.dependency_overrides[get_llm] = lambda: FakeLLM()
    finished(client, client.post("/api/discoveries/private", json={"product_url": URL}))
    run = finished(client, client.post("/api/discoveries/private", json={"product_url": URL, "submit_forms": True}))
    assert [c["submit_forms"] for c in client.calls] == [False, True]
    assert run["status"] == "succeeded" and run["origin"] == "ai-explore-submit"


@pytest.mark.parametrize(
    "body", [{"max_steps": 0}, {"max_minutes": 61}, {"mode": "random"}, {"mode": "links", "submit_forms": True}]
)
def test_bad_limits_are_refused(client, body):
    assert client.post("/api/discoveries/private", json={"product_url": URL, **body}).status_code == 422


def test_progress_is_streamed_with_sse(client):
    run = finished(client, upload(client, {"log": {"entries": acme_app()}}))
    with client.stream("GET", f"/api/discoveries/{run['id']}/events") as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())
    blocks = [b for b in text.split("\n\n") if b]
    kinds = [b.split("\n")[0].removeprefix("event: ") for b in blocks]
    assert kinds == ["progress"] * len(run["events"]) + ["end"]
    first = json.loads(blocks[0].split("data: ", 1)[1])
    assert first["stage"] == "har"
    end = json.loads(blocks[-1].split("data: ", 1)[1])
    assert end["status"] == "succeeded" and "events" not in end
    assert client.get("/api/discoveries/nope/events").status_code == 404
