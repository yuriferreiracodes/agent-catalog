"""The sign-in window: which requests prove a session, and the run from a seen request to a saved session.
The real browser and screen are replaced by fakes; the session test runs against the fake product."""

import contextlib
import time

import pytest

from agentcatalog.connections import browser_login
from agentcatalog.connections.browser_login import Seen, path_key, worth_testing
from agentcatalog.connections.probe import copied_request
from agentcatalog.connections.service import credentials_for

from .test_connections_api import GOOD_SID, client  # noqa: F401 (fixture)

LOGIN = "https://login.acme.test/"


def seen(**changes) -> Seen:
    base = {
        "resource_type": "xhr",
        "method": "GET",
        "url": "https://app.acme.test/api/me?x=1",
        "status": 200,
        "content_type": "application/json",
    }
    return Seen(**{**base, **changes})


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, True),
        ({"resource_type": "fetch"}, True),
        ({"url": "https://acme.test/api/me"}, True),
        ({"resource_type": "document"}, False),  # a page proves nothing: the HTML shell is public
        ({"resource_type": "script"}, False),
        ({"method": "POST"}, False),  # only GET is safe to send again
        ({"status": 302}, False),
        ({"content_type": "text/html; charset=utf-8"}, False),
        ({"url": "https://tracker.example/api/me"}, False),  # cookies only go to the product
        ({"url": "https://notacme.test/api/me"}, False),
    ],
)
def test_which_requests_are_tested(changes, expected):
    assert worth_testing(seen(**changes), "acme.test") is expected


def test_one_test_per_endpoint():
    assert path_key("https://app.acme.test/api/me?x=1") == path_key("https://app.acme.test/api/me?x=2")


def test_copied_request_from_browser_headers():
    copied = copied_request(
        "get",
        "https://app.acme.test/api/me",
        {"Cookie": "sid=abc123; theme=dark", "X-CSRF-Token": "t0k3n", "User-Agent": "UA", "sec-ch-ua": "x"},
    )
    assert copied.method == "GET"
    assert copied.cookies == {"sid": "abc123", "theme": "dark"}
    assert copied.session_headers == {"x-csrf-token": "t0k3n"}
    assert copied.context_headers == {"user-agent": "UA"}


def test_http2_pseudo_headers_are_dropped():
    """Chromium reports `:authority`; it must not pass for an auth header (it has "auth" in its name)."""
    copied = copied_request("GET", "https://app.acme.test/api/me", {":authority": "app.acme.test", ":path": "/api/me"})
    assert copied.session_headers == {} and copied.context_headers == {}


@pytest.fixture
def no_screen(monkeypatch):
    monkeypatch.setattr(browser_login, "display_tools_missing", lambda: [])
    monkeypatch.setattr(browser_login, "check_public_url", lambda url: None)
    monkeypatch.setattr(browser_login, "virtual_screen", contextlib.nullcontext)


def start(client, login_url=LOGIN):  # noqa: F811
    return client.post("/api/connections/acme/browser-login", json={"login_url": login_url})


def wait_done(client):  # noqa: F811
    for _ in range(100):
        found = client.get("/api/connections/acme/browser-login").json()
        if found["state"] not in ("starting", "waiting"):
            return found
        time.sleep(0.05)
    raise AssertionError("the sign-in run did not end")


def test_status_before_any_window(client):  # noqa: F811
    assert client.get("/api/connections/acme/browser-login").json()["state"] == "idle"


@pytest.mark.parametrize("url", ["https://login.evil.test/", "http://login.acme.test/"])
def test_login_page_must_be_the_products(client, no_screen, url):  # noqa: F811
    response = start(client, url)
    assert response.status_code == 400 and "https page of acme.test" in response.json()["detail"]


def test_without_display_tools(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(browser_login, "check_public_url", lambda url: None)
    monkeypatch.setattr(browser_login, "display_tools_missing", lambda: ["Xvfb"])
    response = start(client)
    assert response.status_code == 400 and "Xvfb" in response.json()["detail"]


def test_signed_in_request_is_saved_like_a_pasted_curl(client, no_screen, monkeypatch):  # noqa: F811
    """The first request that does not prove a session is skipped; the next one is tested and saved."""

    def fake_watch(login_url, domain, connect, stop, on_try, on_refused=None, timeout=0):
        assert (login_url, domain) == (LOGIN, "acme.test")
        with contextlib.suppress(browser_login.ConnectError):
            connect(copied_request("GET", "https://app.acme.test/api/me", {"cookie": "sid=expired-cookie-000"}))
        on_try(2, "https://app.acme.test/api/me")
        connect(copied_request("GET", "https://app.acme.test/api/me", {"cookie": f"sid={GOOD_SID}"}))
        return "signed in"

    monkeypatch.setattr(browser_login, "watch_sign_in", fake_watch)
    started = start(client)
    assert started.status_code == 200, started.text
    assert started.json()["viewer_url"].startswith("http://localhost:6080/vnc.html")

    done = wait_done(client)
    assert done["state"] == "connected", done
    session = client.get("/api/connections/acme").json()["session"]
    assert session["cookie_names"] == ["sid"] and session["test"]["ok"]
    creds = credentials_for(client.app.state.connections.vault, "acme")
    assert creds.session_cookies["sid"].get_secret_value() == GOOD_SID
    assert GOOD_SID not in str(done)


def test_cancel(client, no_screen, monkeypatch):  # noqa: F811
    def fake_watch(login_url, domain, connect, stop, on_try, on_refused=None, timeout=0):
        stop.wait(5)
        raise browser_login.LoginError("cancelled")

    monkeypatch.setattr(browser_login, "watch_sign_in", fake_watch)
    start(client)
    assert start(client).status_code == 400  # one window at a time
    client.delete("/api/connections/acme/browser-login")
    assert wait_done(client)["state"] == "cancelled"
    assert client.get("/api/connections/acme").json()["session"] is None
