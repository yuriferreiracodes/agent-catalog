"""The Playwright recorder against a small local web app (real headless Chromium).

Skipped when Chromium is not installed (`uv run playwright install chromium`); CI installs it.
"""

import os

import pytest

from agentcatalog.discovery.recorder import (
    Recorder,
    SessionInvalid,
    browser_cookies,
    explore_with_session,
    follow_link,
)

from . import fake_web_app


def _chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


_skip_without_chromium = pytest.mark.skipif(
    os.environ.get("REQUIRE_BROWSER") != "1" and not _chromium_ready(), reason="Chromium not installed"
)


def needs_browser(test):
    """Real headless Chromium: skipped without it, and marked `slow` (`pytest -m "not slow"` skips it)."""
    return pytest.mark.slow(_skip_without_chromium(test))


ALLOW_LOCAL = lambda url: None  # noqa: E731 - the test app runs on localhost


@pytest.fixture
def app():
    url, server = fake_web_app.start()
    yield url
    server.shutdown()


@needs_browser
def test_auto_explore_records_calls_and_never_sends_writes(app):
    events = []
    entries, pages, held = explore_with_session(
        [f"{app}/"], {"sid": "s3cret-session-value"}, None, 10, lambda s, m, **_: events.append(m), check=ALLOW_LOCAL
    )
    assert pages == 3 and held == 1
    calls = {(e["request"]["method"], e["request"]["url"].removeprefix(app)) for e in entries}
    assert ("GET", "/api/v1/contacts?limit=10&sort=desc") in calls
    assert ("GET", "/api/v1/lists/12345/contacts") in calls
    assert ("POST", "/api/v1/contacts") in calls  # found...
    hits = fake_web_app.Handler.hits
    assert "POST /api/v1/contacts" not in hits  # ...but never sent
    assert not [h for h in hits if h.startswith("WS")]  # a WebSocket never reaches the server either
    assert not [h for h in hits if "logout" in h or "delete" in h]  # risky links are not opened
    assert any("writes held back" in m for m in events)


@needs_browser
def test_expired_session_is_reported(app):
    with pytest.raises(SessionInvalid, match="login page"):
        explore_with_session([f"{app}/"], {"sid": "old"}, None, 5, check=ALLOW_LOCAL)


@needs_browser
def test_requests_to_private_addresses_are_blocked(app):
    # the real check: localhost is not a public address, so nothing is loaded at all
    with pytest.raises(Exception, match="non-public"):
        explore_with_session([f"{app}/"], {"sid": "s3cret-session-value"}, None, 5)


def test_risky_or_foreign_links_are_not_followed():
    assert follow_link("https://app.acme.test/contacts", "acme.test")
    for link in (
        "https://app.acme.test/logout",
        "https://app.acme.test/contacts/delete/3",
        "https://app.acme.test/account?action=unsubscribe",
        "https://evil.test/contacts",
        "https://app.acme.test/export.pdf",
        "https://login.acme.test/",
    ):
        assert not follow_link(link, "acme.test"), link


def test_session_cookies_cover_the_product_domain():
    cookies = browser_cookies({"sid": "abc", "note": "Horário", "__Host-x": "1"}, "https://app.acme.test/")
    assert {"name": "sid", "value": "abc", "domain": ".acme.test", "path": "/", "secure": True} in cookies
    assert {"name": "__Host-x", "value": "1", "url": "https://app.acme.test/"} in cookies
    assert all(c["name"] != "note" for c in cookies)  # browsers refuse non-ASCII values


class FakeRoute:
    def __init__(self):
        self.did = None

    def continue_(self):
        self.did = "sent"

    def abort(self, reason):
        self.did = "held"


class FakeRequest:
    def __init__(self, method, url, resource_type="fetch"):
        self.method, self.url, self.resource_type = method, url, resource_type
        self.headers, self.post_data = {"content-type": "application/json"}, '{"name": "x"}'


def test_held_writes_never_leave_for_any_domain():
    """Before, only writes to the product were held: a write to another domain was sent."""
    recorder = Recorder("acme.test", resolve=lambda url: None)
    recorder.hold_writes = True
    cases = {
        "own api": FakeRequest("POST", "https://api.acme.test/contacts"),
        "other domain": FakeRequest("POST", "https://tracker.other.test/collect"),
        "form post": FakeRequest("POST", "https://app.acme.test/save", "document"),
        "beacon": FakeRequest("POST", "https://api.acme.test/beacon", "ping"),
        "read": FakeRequest("GET", "https://api.acme.test/contacts"),
    }
    done = {}
    for name, request in cases.items():
        route = FakeRoute()
        recorder._route(route, request)
        done[name] = route.did
    assert done == {"own api": "held", "other domain": "held", "form post": "held", "beacon": "held", "read": "sent"}
    assert recorder.held == 1 and recorder.entries[0]["_notSent"]  # only the product's own API call is kept
