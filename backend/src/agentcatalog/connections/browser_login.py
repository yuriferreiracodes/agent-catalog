"""Sign in to the product in a browser window the app opens, and keep that session.

The app cannot read another site's cookies from the user's own browser (same-origin rules),
so it opens its own Chromium on a virtual screen (TigerVNC Xvnc), shown in the page through noVNC.
The user signs in as usual. The app watches the window's network calls: the first signed-in
GET to the product's own domain that returns data (not HTML) is tested and saved exactly like
a pasted cURL (`ConnectionService.connect_copied`). Then the window closes.

The app never types or clicks in the window: the user drives it (CLAUDE.md rule 5).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel

from agentcatalog.catalog.store import now_iso
from agentcatalog.connections.probe import CopiedRequest, copied_request
from agentcatalog.connections.service import SESSION_HOURS_DEFAULT, ConnectError, ConnectionService
from agentcatalog.discovery.spec_finder import registrable_domain
from agentcatalog.discovery.url_guard import check_public_url

log = logging.getLogger(__name__)

DISPLAY = ":99"
SCREEN = (1280, 800)
VNC_PORT = 5900
VIEWER_PORT = 6080  # inside the container; Compose maps it to the host
TIMEOUT_SECONDS = 10 * 60
MAX_TRIES = 200  # requests tested before giving up (login pages send analytics calls too)
DATA_TYPES = {"xhr", "fetch"}

State = Literal["idle", "starting", "waiting", "connected", "failed", "cancelled"]


class BrowserLoginStatus(BaseModel):
    product: str | None = None
    state: State = "idle"
    detail: str = ""
    viewer_url: str | None = None
    tried: int = 0
    last_refusal: str = ""  # why the last request seen did not prove a session (no secrets)
    started_at: str | None = None


class LoginError(ValueError):
    """The sign-in window cannot start (bad URL, no display tools)."""


@dataclass
class Seen:
    """A network call of the window, as Playwright reports it (no secrets kept outside memory)."""

    resource_type: str
    method: str
    url: str
    status: int
    content_type: str


def worth_testing(seen: Seen, domain: str) -> bool:
    """A GET to the product's own domain that returned data: the same kind of request
    the user would copy as cURL. Pages, scripts and images prove nothing about the session."""
    host = urlsplit(seen.url).hostname or ""
    return (
        seen.resource_type in DATA_TYPES
        and seen.method == "GET"
        and 200 <= seen.status < 300
        and "html" not in seen.content_type
        and (host == domain or host.endswith("." + domain))
    )


def path_key(url: str) -> str:
    """One test per endpoint: the same path with another query string proves nothing new."""
    parts = urlsplit(url)
    return f"{parts.hostname}{parts.path}"


# -- virtual screen + viewer ---------------------------------------------------------------


def display_tools_missing() -> list[str]:
    return [tool for tool in ("Xvnc", "websockify") if shutil.which(tool) is None]


def wait_for_port(port: int, seconds: float = 10) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return
        time.sleep(0.1)
    raise LoginError(f"the sign-in window viewer did not start on port {port}")


@contextlib.contextmanager
def virtual_screen() -> Iterator[None]:
    """Xvnc (the screen and its VNC server in one: TigerVNC, which takes the viewer's keys as they are)
    + websockify/noVNC (shows it in a web page)."""
    missing = display_tools_missing()
    if missing:
        raise LoginError(f"the sign-in window needs {', '.join(missing)} (installed in the Docker image)")
    width, height = SCREEN
    procs: list[subprocess.Popen[bytes]] = []

    def start(*cmd: str) -> None:
        procs.append(subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    try:
        # no VNC password: the viewer port is bound to 127.0.0.1 on the host (docker-compose.yml)
        start("Xvnc", DISPLAY, "-geometry", f"{width}x{height}", "-depth", "24", "-SecurityTypes", "None",
              "-localhost", "-rfbport", str(VNC_PORT), "-AlwaysShared", "-nolisten", "tcp")  # fmt: skip
        wait_for_port(VNC_PORT)
        web = "/usr/share/novnc"
        start("websockify", "--web", web, f"0.0.0.0:{VIEWER_PORT}", f"localhost:{VNC_PORT}")
        wait_for_port(VIEWER_PORT)  # the page loads the viewer as soon as the state is "waiting"
        yield
    finally:
        for proc in reversed(procs):
            proc.terminate()
        for proc in procs:
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(timeout=5)


# -- the sign-in run -------------------------------------------------------------------------

ConnectFn = Callable[[CopiedRequest], None]  # raises ConnectError when the request does not prove a session


def watch_sign_in(
    login_url: str,
    domain: str,
    connect: ConnectFn,
    stop: threading.Event,
    on_try: Callable[[int, str], None],
    on_refused: Callable[[str], None] = lambda reason: None,
    timeout: float = TIMEOUT_SECONDS,
) -> str:
    """Open the login page in a visible Chromium and wait until one signed-in request works.
    Returns the final state's detail; raises LoginError on timeout or when the user cancels."""
    from playwright.sync_api import sync_playwright

    width, height = SCREEN
    pending: list[tuple[str, dict[str, str]]] = []
    tested: set[str] = set()

    def on_response(response: Any) -> None:
        request = response.request
        seen = Seen(
            request.resource_type, request.method, request.url, response.status,
            response.headers.get("content-type", ""),
        )  # fmt: skip
        if worth_testing(seen, domain) and path_key(seen.url) not in tested:
            try:
                headers = request.all_headers()  # with the Cookie header, which `headers` leaves out
            except Exception:  # the page navigated away: the next call will do
                return
            tested.add(path_key(seen.url))
            pending.append((seen.url, headers))

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            env={**os.environ, "DISPLAY": DISPLAY},
            args=[
                f"--window-size={width},{height}",
                "--window-position=0,0",
                "--disable-dev-shm-usage",
                # a person signs in here, not a script: without these, Google sign-in refuses the
                # window ("this browser may not be secure") because it looks automated
                "--disable-blink-features=AutomationControlled",
            ],
            ignore_default_args=["--enable-automation"],
        )
        try:
            context = browser.new_context(no_viewport=True, service_workers="block")
            context.on("response", on_response)
            page = context.new_page()
            page.goto(login_url, wait_until="domcontentloaded")
            deadline = time.monotonic() + timeout
            tries = 0
            while time.monotonic() < deadline:
                if stop.is_set():
                    raise LoginError("cancelled")
                while pending and tries < MAX_TRIES:
                    url, headers = pending.pop(0)
                    tries += 1
                    on_try(tries, url.split("?")[0])
                    try:
                        connect(copied_request("GET", url, headers))
                        return f"signed in: tested with GET {url.split('?')[0]}"
                    except ConnectError as exc:
                        log.warning("sign-in window: %s not a session proof: %s", url.split("?")[0], exc)
                        on_refused(f"{url.split('?')[0]}: {exc}")
                if tries >= MAX_TRIES:
                    raise LoginError(f"{tries} requests tested, none proved a signed-in session")
                page.wait_for_timeout(500)  # lets Playwright deliver the window's events
            raise LoginError("timed out: no signed-in request seen in 10 minutes")
        finally:
            browser.close()


class BrowserLogin:
    """One sign-in window at a time (one virtual screen). Runs in a thread; status is polled."""

    def __init__(self, connections: ConnectionService, viewer_url: str):
        self.connections = connections
        self.viewer_url = viewer_url.rstrip("/")
        self._status = BrowserLoginStatus()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def status(self) -> BrowserLoginStatus:
        with self._lock:
            return self._status.model_copy()

    def _set(self, **fields: Any) -> None:
        with self._lock:
            self._status = self._status.model_copy(update=fields)

    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    async def start(
        self, product: str, login_url: str, hours: int = SESSION_HOURS_DEFAULT, product_url: str | None = None
    ) -> BrowserLoginStatus:
        if self.running():
            raise LoginError("a sign-in window is already open: finish or cancel it first")
        product_url = await self.connections.product_url(product, product_url)
        domain = registrable_domain(product_url)
        host = urlsplit(login_url).hostname or ""
        if urlsplit(login_url).scheme != "https" or not (host == domain or host.endswith("." + domain)):
            raise LoginError(f"the login page must be an https page of {domain}")
        await asyncio.to_thread(check_public_url, login_url)
        missing = display_tools_missing()
        if missing:
            raise LoginError(f"the sign-in window needs {', '.join(missing)}: run the app with Docker Compose")
        loop = asyncio.get_running_loop()

        def connect(copied: CopiedRequest) -> None:
            future = asyncio.run_coroutine_threadsafe(
                self.connections.connect_copied(product, copied, hours, product_url), loop
            )
            future.result(timeout=60)

        def run() -> None:
            try:
                with virtual_screen():
                    self._set(state="waiting", detail="sign in in the window below")
                    detail = watch_sign_in(
                        login_url,
                        domain,
                        connect,
                        self._stop,
                        lambda n, url: self._set(tried=n, detail=f"testing {url}"),
                        lambda reason: self._set(last_refusal=reason),
                    )
                self._set(state="connected", detail=detail)
            except LoginError as exc:
                state: State = "cancelled" if self._stop.is_set() else "failed"
                self._set(state=state, detail=str(exc))
            except Exception as exc:  # a browser crash must end the run, not hang it
                log.exception("sign-in window failed")
                self._set(state="failed", detail=f"the browser stopped: {exc.__class__.__name__}")

        self._stop.clear()
        self._status = BrowserLoginStatus(
            product=product,
            state="starting",
            detail="opening the browser",
            viewer_url=f"{self.viewer_url}/vnc.html?autoconnect=true&resize=scale&reconnect=true&path=websockify",
            started_at=now_iso(),
        )
        self._thread = threading.Thread(target=run, name="browser-login", daemon=True)
        self._thread.start()
        return self.status()

    def cancel(self) -> BrowserLoginStatus:
        self._stop.set()
        return self.status()
