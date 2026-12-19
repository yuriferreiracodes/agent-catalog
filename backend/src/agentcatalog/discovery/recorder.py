"""Record the web app's network calls with Playwright.

Two ways, both produce HAR entries for `private.discover_private`:

* `explore_with_session`: headless browser with the session the user connected
  (cookies from the vault). It opens the app and **auto-explores**: it visits the
  app's own links, page after page, and records the fetch/XHR calls each page makes.
* `record_interactive` (CLI): a visible browser. The user signs in and clicks around;
  auto-explore can run first.

Safety rules (the user's real account):
* Only navigation: it opens links, it never clicks buttons or fills forms.
* Links that look dangerous (logout, delete, unsubscribe...) are skipped.
* During auto-explore every write call (POST/PUT/PATCH/DELETE) is **held back**, to any
  domain: the product's own API calls are recorded (so the action is found), and nothing
  is sent, so no data changes anywhere. With `fake_ok` (the "submit forms" mode) the page
  gets a fake `200 {}` instead of an error, so a form can go on to its next screen.
  WebSockets are not HTTP requests and `context.route` does not see them: while writes are
  held, a WebSocket never connects to the server (the page gets a socket that goes nowhere).
  Service workers are blocked too, so no background script can act on its own.
* Every request goes through the public-address check (no calls to private networks).
* Images, fonts and media are not loaded (faster, and not needed).

Playwright is used to see the calls, never to run actions (CLAUDE.md rule 5).
"""

from __future__ import annotations

import contextlib
import re
import threading
from collections import deque
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from agentcatalog.discovery.capture import STATIC_PATH
from agentcatalog.discovery.spec_finder import Emit, noop, registrable_domain
from agentcatalog.discovery.url_guard import BlockedURL, check_public_url

RISKY_LINK = re.compile(
    r"log-?out|sign-?out|logoff|delete|remove|unsubscribe|deactivate|disable|cancel|close-account|revoke|"
    r"reset|destroy|purge|billing|payment|checkout|upgrade|pricing|invoice",
    re.IGNORECASE,
)
LOGIN_PAGE = re.compile(r"log-?in|sign-?in|auth/|sso", re.IGNORECASE)
SKIP_RESOURCES = {"image", "media", "font"}
API_RESOURCES = {"xhr", "fetch"}
READ_METHODS = {"GET", "HEAD", "OPTIONS"}
MAX_BODY = 2_000_000


class SessionInvalid(RuntimeError):
    pass


def in_domain(url: str, domain: str) -> bool:
    host = urlsplit(url).hostname or ""
    return host == domain or host.endswith(f".{domain}")


class Recorder:
    """Listens to a browser context and keeps the product's fetch/XHR calls as HAR entries."""

    def __init__(self, domain: str, resolve: Callable[[str], None] = check_public_url):
        self.domain = domain
        self.entries: list[dict[str, Any]] = []
        self.hold_writes = False
        self.fake_ok = False  # answer a held write with 200 {} instead of an error ("submit forms" mode)
        self.held = 0
        self.sockets_held = 0  # WebSockets that never reached the server
        self._check = resolve
        self._hosts: dict[str, bool] = {}

    def attach(self, context: Any) -> None:
        context.route("**/*", self._route)
        context.route_web_socket(re.compile(".*"), self._socket)
        context.on("requestfinished", self._finished)

    def _socket(self, socket: Any) -> None:
        """A WebSocket can send anything (a chat message, a command): while writes are held it is never
        connected to the server. Not calling `connect_to_server` keeps every message inside the browser."""
        if self.hold_writes or not self._public(socket.url):
            self.sockets_held += 1
            return
        socket.connect_to_server()

    def _public(self, url: str) -> bool:
        parts = urlsplit(url)
        if parts.scheme in ("data", "blob", "about"):
            return True
        host = parts.hostname or ""
        if host not in self._hosts:
            try:
                self._check(url)
                self._hosts[host] = True
            except BlockedURL:
                self._hosts[host] = False
        return self._hosts[host]

    def _route(self, route: Any, request: Any) -> None:
        if request.resource_type in SKIP_RESOURCES or not self._public(request.url):
            route.abort("blockedbyclient")
            return
        if self.hold_writes and request.method not in READ_METHODS:
            self._hold(route, request)
            return
        route.continue_()

    def _hold(self, route: Any, request: Any) -> None:
        """Never sent, whatever the domain or kind (fetch, a form post, a beacon): only the
        product's own API calls are kept, they are what a catalog action is made of."""
        api = request.resource_type in API_RESOURCES
        if api and in_domain(request.url, self.domain):
            self.held += 1
            self.entries.append(_entry(request, None, None, not_sent=True))
        if self.fake_ok and api:
            route.fulfill(status=200, content_type="application/json", body="{}")
        else:
            route.abort("blockedbyclient")

    def _finished(self, request: Any) -> None:
        if request.resource_type not in API_RESOURCES or not in_domain(request.url, self.domain):
            return
        try:
            response = request.response()
            body = None
            if response is not None:
                content_type = response.headers.get("content-type", "")
                if "json" in content_type or "text/plain" in content_type:
                    raw = response.body()
                    body = raw.decode("utf-8", "replace") if len(raw) <= MAX_BODY else None
            self.entries.append(_entry(request, response, body))
        except Exception:  # the page navigated away and the body is gone: skip this call
            return


def _har_headers(headers: dict[str, str]) -> list[dict[str, str]]:
    return [{"name": k, "value": v} for k, v in headers.items()]


def _entry(request: Any, response: Any, body: str | None, not_sent: bool = False) -> dict[str, Any]:
    headers = request.all_headers() if not not_sent else request.headers
    entry: dict[str, Any] = {
        "request": {"method": request.method, "url": request.url, "headers": _har_headers(headers)},
        "response": {"status": 0, "headers": [], "content": {}},
        "_resourceType": request.resource_type,
    }
    if request.post_data:
        entry["request"]["postData"] = {"mimeType": headers.get("content-type", ""), "text": request.post_data}
    if response is not None:
        res_headers = response.headers
        entry["response"] = {
            "status": response.status,
            "headers": _har_headers(res_headers),
            "content": {"mimeType": res_headers.get("content-type", ""), "text": body},
        }
    if not_sent:
        entry["_notSent"] = True
    return entry


# -- auto-explore -----------------------------------------------------------------------


def link_key(url: str) -> str:
    """Pages are the same if path (and a `#/route` fragment) are the same."""
    parts = urlsplit(url)
    fragment = parts.fragment if parts.fragment.startswith("/") else ""
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/") or "/", "", fragment))


def follow_link(url: str, domain: str) -> bool:
    parts = urlsplit(url)
    return (
        parts.scheme in ("http", "https")
        and in_domain(url, domain)
        and not RISKY_LINK.search(f"{parts.path}?{parts.query}#{parts.fragment}")
        and not STATIC_PATH.search(parts.path)
        and not LOGIN_PAGE.search(parts.hostname or "")
    )


def settle(page: Any) -> None:
    """Wait until the page has made its calls (SPAs keep loading after the page event)."""
    with contextlib.suppress(Exception):  # apps with polling never go idle; a short wait is enough
        page.wait_for_load_state("networkidle", timeout=8000)
    page.wait_for_timeout(1000)


def explore(context: Any, recorder: Recorder, start_urls: list[str], max_pages: int, emit: Emit = noop) -> int:
    """Visit the app's own links, breadth first. Returns the number of pages seen."""
    page = context.new_page()
    queue, seen, visited = deque(start_urls), set(), 0
    recorder.hold_writes = True
    try:
        while queue and visited < max_pages:
            url = queue.popleft()
            key = link_key(url)
            if key in seen:
                continue
            seen.add(key)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
            except Exception as exc:  # one broken page must not stop the run
                emit("explore", f"could not open {urlsplit(url).path}: {exc.__class__.__name__}")
                continue
            settle(page)
            landed = urlsplit(page.url)
            if LOGIN_PAGE.search(f"{landed.hostname}{landed.path}"):
                if visited == 0:
                    raise SessionInvalid(
                        "the app sent the browser to its login page: the session is expired or was logged out. "
                        "Connect the browser session again."
                    )
                continue
            visited += 1
            emit("explore", f"page {visited}/{max_pages}: {landed.path or '/'} ({len(recorder.entries)} calls so far)")
            seen.add(link_key(page.url))
            links = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
            queue.extend(link for link in links if follow_link(link, recorder.domain) and link_key(link) not in seen)
    finally:
        recorder.hold_writes = False
        page.close()
    return visited


def browser_cookies(cookies: dict[str, str], start_url: str) -> list[dict[str, Any]]:
    """The session's cookies for the whole product domain (the app and its API hosts)."""
    domain = registrable_domain(start_url)
    out = []
    for name, value in cookies.items():
        if not value.isascii() or ";" in value:  # browsers refuse these; they are never the session cookie
            continue
        if name.startswith("__Host-") or "." not in domain:  # host-only cookies (and localhost in tests)
            out.append({"name": name, "value": value, "url": start_url})
        else:
            out.append({"name": name, "value": value, "domain": f".{domain}", "path": "/", "secure": True})
    return out


@contextlib.contextmanager
def session_browser(
    start_url: str,
    cookies: dict[str, str],
    user_agent: str | None,
    check: Callable[[str], None] = check_public_url,
) -> Iterator[tuple[Any, Recorder]]:
    """A headless browser signed in with the connected session, recording the product's calls.

    Yields (browser context, recorder). Pop-ups are closed, dialogs dismissed, downloads refused."""
    from playwright.sync_api import sync_playwright

    check(start_url)
    domain = registrable_domain(start_url)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            # no service workers: a background script must not act outside the explorer's control
            context = browser.new_context(
                user_agent=user_agent or None, accept_downloads=False, service_workers="block"
            )
            for cookie in browser_cookies(cookies, start_url):
                try:
                    context.add_cookies([cookie])
                except Exception:  # one odd cookie must not stop the run
                    continue
            recorder = Recorder(domain, check)
            recorder.attach(context)
            context.on("page", _no_popups)
            yield context, recorder
        finally:
            browser.close()


def _no_popups(page: Any) -> None:
    """Only the explorer's own page may stay open: a new tab or window is closed at once."""
    page.on("dialog", lambda dialog: dialog.dismiss())
    if page.opener() is not None:
        page.close()


def explore_with_session(
    start_urls: list[str],
    cookies: dict[str, str],
    user_agent: str | None,
    max_pages: int,
    emit: Emit = noop,
    check: Callable[[str], None] = check_public_url,
) -> tuple[list[dict[str, Any]], int, int]:
    """Headless auto-explore with a connected session. Returns (HAR entries, pages, writes held)."""
    for url in start_urls:
        check(url)
    with session_browser(start_urls[0], cookies, user_agent, check) as (context, recorder):
        emit("explore", f"opening {start_urls[0]} with the connected session (headless)")
        pages = explore(context, recorder, start_urls, max_pages, emit)
        emit("explore", f"auto-explore done: {pages} pages, {recorder.held} writes held back (not sent)")
    return recorder.entries, pages, recorder.held


def record_interactive(
    start_url: str,
    profile_dir: Path,
    explore_pages: int = 0,
    cdp_url: str | None = None,
    ai_explore: Callable[[Any, Recorder, str], Any] | None = None,
    emit: Emit = noop,
    prompt: Callable[[str], None] = print,
) -> list[dict[str, Any]]:
    """A visible browser for the user. Sign in, optionally auto-explore, then click around.

    Pressing Enter in the terminal moves to the next step. The browser must keep
    running meanwhile, so the terminal is read in a thread and Playwright keeps working.
    """
    from playwright.sync_api import sync_playwright

    check_public_url(start_url)
    domain = registrable_domain(start_url)
    with sync_playwright() as p:
        if cdp_url:  # the user's own Chrome, started with --remote-debugging-port
            browser = p.chromium.connect_over_cdp(cdp_url)
            context = browser.contexts[0] if browser.contexts else browser.new_context()
        else:  # a profile kept in DATA_DIR (git-ignored): sign in once, stays signed in
            profile_dir.mkdir(parents=True, exist_ok=True)
            context = p.chromium.launch_persistent_context(str(profile_dir), headless=False)
        recorder = Recorder(domain)
        recorder.attach(context)
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(start_url)
        _wait_enter(page, prompt, "Sign in to the app in the browser window, then press Enter here.")
        if ai_explore is not None:
            ai_explore(context, recorder, page.url)  # you can watch the LLM explore in the window
        elif explore_pages:
            pages = explore(context, recorder, [page.url], explore_pages, emit)
            emit("explore", f"auto-explore done: {pages} pages, {recorder.held} writes held back (not sent)")
        _wait_enter(
            page,
            prompt,
            "Now use the app like a user (open lists, create a test contact...). Press Enter here to finish.",
        )
        context.close()
    return recorder.entries


def _wait_enter(page: Any, prompt: Callable[[str], None], message: str) -> None:
    done = threading.Event()
    prompt(message)
    threading.Thread(target=lambda: (input(), done.set()), daemon=True).start()
    while not done.is_set():
        try:
            page.wait_for_timeout(300)  # keeps Playwright handling the browser's events
        except Exception:  # the user closed the window: stop waiting
            return
