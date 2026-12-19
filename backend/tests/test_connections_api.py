"""Connect, test and disconnect through the API, with a real MongoDB and a fake product."""

import httpx
import pytest
from fastapi.testclient import TestClient

from agentcatalog.api.app import create_app
from agentcatalog.connections.secrets import redactor
from agentcatalog.connections.service import credentials_for

from . import test_auth_detect
from .factories import action, contact_actions, meta

GOOD_KEY = "xkeysib-" + "g00d" * 12
BAD_KEY = "xkeysib-" + "bad0" * 12
GOOD_SID = "session-cookie-" + "s" * 20
CURL = (
    "curl 'https://app.acme.test/api/me' -H 'accept: application/json' "
    f"-H 'x-csrf-token: csrf-123456' -b 'sid={GOOD_SID}'"
)


def product(request: httpx.Request) -> httpx.Response:
    if request.url.host == "api.acme.test":
        return httpx.Response(200 if request.headers.get("api-key") == GOOD_KEY else 401, json={})
    if request.url.host == "app.acme.test":
        if request.url.path == "/page":  # the app's HTML shell: 200 for everyone
            return httpx.Response(200, text="<html></html>", headers={"content-type": "text/html"})
        if f"sid={GOOD_SID}" in request.headers.get("cookie", ""):
            return httpx.Response(200, json={"email": "me@acme.test"})
        return httpx.Response(302, headers={"location": "https://acme.test/login"})
    return httpx.Response(404)


@pytest.fixture
def client(mongo_settings):
    with TestClient(create_app(mongo_settings)) as c:
        c.app.state.connections.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(product))
        c.portal.call(
            c.app.state.catalog.save, meta(), contact_actions() + [action("account", "GET", "/account")], "manual"
        )
        yield c


def put_key(client, **body):
    return client.put("/api/connections/acme/api-key", json={"method_id": "api-key", **body})


def put_session(client, curl=CURL):
    return client.put("/api/connections/acme/session", json={"curl": curl})


def test_api_key_is_saved_only_after_a_good_test(client, mongo_settings):
    assert client.get("/api/connections/acme").json() == {
        "product": "acme",
        "api_key": None,
        "session": None,
        "env_api_key_available": False,
    }
    bad = put_key(client, api_key=BAD_KEY)
    assert bad.status_code == 400 and "refused" in bad.json()["detail"]
    assert client.get("/api/connections/acme").json()["api_key"] is None

    ok = put_key(client, api_key=GOOD_KEY)
    assert ok.status_code == 200, ok.text
    assert GOOD_KEY not in ok.text
    key = ok.json()["api_key"]
    assert key["hint"] == "xkey…g00d" and key["source"] == "entered"
    assert key["test"]["ok"] and key["test"]["target"] == "GET https://api.acme.test/v3/account"

    vault = client.app.state.connections.vault
    assert GOOD_KEY.encode() not in vault.path.read_bytes()  # encrypted at rest
    assert credentials_for(vault, "acme").api_keys["api-key"].get_secret_value() == GOOD_KEY
    stored = client.portal.call(client.app.state.connections.items.find_one, {"_id": "acme"})
    assert GOOD_KEY not in str(stored)  # MongoDB never holds the secret


def test_api_key_from_environment(client, monkeypatch):
    assert put_key(client, use_env=True).status_code == 400  # not set
    monkeypatch.setenv("ACME_API_KEY", GOOD_KEY)
    assert client.get("/api/connections/acme").json()["env_api_key_available"] is True
    assert put_key(client, use_env=True).json()["api_key"]["source"] == "environment"


def test_unknown_method_and_product(client):
    assert put_key(client, method_id="oauth", api_key=GOOD_KEY).status_code == 400
    assert (
        client.put("/api/connections/nope/api-key", json={"method_id": "api-key", "api_key": GOOD_KEY}).status_code
        == 404
    )


def test_browser_session(client):
    ok = put_session(client)
    assert ok.status_code == 200, ok.text
    assert GOOD_SID not in ok.text and "csrf-123456" not in ok.text
    session = ok.json()["session"]
    assert session["cookie_names"] == ["sid"] and session["header_names"] == ["x-csrf-token"]
    assert session["test"]["ok"] and not session["expired"]

    creds = credentials_for(client.app.state.connections.vault, "acme")
    assert creds.session_cookies["sid"].get_secret_value() == GOOD_SID
    assert creds.session_headers["x-csrf-token"].get_secret_value() == "csrf-123456"
    assert creds.session_headers["accept"].get_secret_value() == "application/json"  # sent again, not masked
    assert redactor.redact("accept: application/json") == "accept: application/json"


@pytest.mark.parametrize(
    ("curl", "error"),
    [
        (CURL.replace("app.acme.test", "evil.test"), "not to acme.test"),
        (CURL + " --data-raw '{}'", "copy a GET request"),
        (CURL.replace(GOOD_SID, "expired-cookie-000000"), "not signed in"),
        ("curl 'https://app.acme.test/api/me'", "no cookies"),
        (CURL.replace("/api/me", "/page"), "HTML page"),
        ("hello world", "starts with curl"),
    ],
)
def test_bad_sessions_are_refused(client, curl, error):
    response = put_session(client, curl)
    assert response.status_code == 400 and error in response.json()["detail"]
    assert client.get("/api/connections/acme").json()["session"] is None


def test_retest_and_disconnect(client):
    put_key(client, api_key=GOOD_KEY)
    put_session(client)
    status = client.post("/api/connections/acme/test").json()
    assert status["api_key"]["test"]["ok"] and status["session"]["test"]["ok"]

    assert client.delete("/api/connections/acme").status_code == 204
    assert client.get("/api/connections/acme").json()["api_key"] is None
    assert client.app.state.connections.vault.get("acme") == {}


def test_options(client, monkeypatch):
    fake = httpx.Client(transport=httpx.MockTransport(test_auth_detect.handler), follow_redirects=True)
    monkeypatch.setattr("agentcatalog.discovery.auth_detect.guarded_client", lambda *a, **k: fake)
    found = client.get("/api/connections/options", params={"product_url": "acme.test"}).json()
    assert found["product"] == "acme" and found["catalog_found"] is True
    assert [a["id"] for a in found["api"]] == ["api-key"]
    assert found["browser"]["login_url"] == "https://app.acme.test/sign-in"
    assert client.get("/api/connections/options", params={"product_url": "ftp://x"}).status_code == 422


@pytest.fixture
def fresh(mongo_settings):
    """A new install: no catalog yet."""
    with TestClient(create_app(mongo_settings)) as c:
        c.app.state.connections.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(product))
        yield c


def test_a_session_connects_before_discovery_with_the_product_url(fresh):
    """Connections comes first in the menu: the session needs only the URL the user typed."""
    ok = fresh.put("/api/connections/acme/session", json={"curl": CURL, "product_url": "https://www.acme.test"})
    assert ok.status_code == 200 and ok.json()["session"]["test"]["ok"]
    creds = credentials_for(fresh.app.state.connections.vault, "acme")
    assert creds.session_cookies["sid"].get_secret_value() == GOOD_SID


@pytest.mark.parametrize(
    ("body", "code", "error"),
    [
        ({"curl": CURL}, 404, "enter the product URL first"),
        ({"curl": CURL.replace("app.acme.test", "app.evil.test"), "product_url": "acme.test"}, 400, "not to acme.test"),
        ({"curl": CURL, "product_url": "https://www.other.test"}, 400, "is not the product acme"),
        ({"curl": CURL, "product_url": "ftp://acme.test"}, 422, ""),
    ],
)
def test_a_session_before_discovery_is_still_checked(fresh, body, code, error):
    response = fresh.put("/api/connections/acme/session", json=body)
    assert response.status_code == code and error in str(response.json()["detail"])
    assert fresh.get("/api/connections/acme").json()["session"] is None


def test_the_api_key_still_needs_a_catalog(fresh):
    """API login methods come from the product's API spec, found by discovery."""
    response = fresh.put("/api/connections/acme/api-key", json={"method_id": "api-key", "api_key": GOOD_KEY})
    assert response.status_code == 404 and "run discovery first" in response.json()["detail"]
