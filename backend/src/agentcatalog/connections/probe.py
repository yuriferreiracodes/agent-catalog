"""Test that a credential works, without changing anything in the account.

* API key: call one read-only action from the catalog that needs no inputs, preferring
  ones that look like "who am I" (`/account`, `/me`, `/user`...).
* Browser session: the user pastes one request copied from the signed-in web app
  ("Copy as cURL"). We keep its cookies and auth headers, and replay that same request.
  Only GET requests are accepted, so a test can never create or delete data.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field

import httpx

from agentcatalog.catalog.invocation import (
    Credentials,
    InvocationError,
    build_request,
    input_schema,
    send,
    utf8_headers,
)
from agentcatalog.catalog.model import Action, AuthMethod
from agentcatalog.discovery.url_guard import BlockedURL

WHOAMI = re.compile(r"/(account|me|user|users/me|profile|whoami|organization|identity)(/|$)", re.I)
# request headers that carry the session (besides cookies); everything else is dropped
SESSION_HEADER = re.compile(r"(authorization|csrf|xsrf|token|session|auth)", re.I)
# not secret, but apps check them: a session is often bound to the browser that signed in
# (same User-Agent), and APIs check Origin/Referer
CONTEXT_HEADERS = {"origin", "referer", "x-requested-with", "user-agent", "accept", "accept-language"}


@dataclass
class CheckResult:
    ok: bool
    status_code: int | None
    detail: str
    target: str  # what was called, without secrets ("GET https://api.x.com/v3/account")


class CurlError(ValueError):
    pass


@dataclass
class CopiedRequest:
    method: str
    url: str
    cookies: dict[str, str] = field(default_factory=dict)
    session_headers: dict[str, str] = field(default_factory=dict)  # secret
    context_headers: dict[str, str] = field(default_factory=dict)  # not secret


# -- API key ----------------------------------------------------------------------


def pick_test_action(actions: list[Action]) -> Action | None:
    """A GET action with no required inputs; "who am I" endpoints first, then short paths."""
    candidates = [
        a for a in actions if a.method == "GET" and a.visibility != "private" and not input_schema(a)["required"]
    ]
    candidates.sort(key=lambda a: (not WHOAMI.search(a.path), a.path.count("/"), len(a.path)))
    return candidates[0] if candidates else None


def explain(status: int) -> str:
    if status in (401, 403):
        return f"the product refused the credential (HTTP {status}): check that it is valid and not expired"
    if 300 <= status < 400:
        return "redirected, probably to the login page: the session is not signed in"
    if status == 429:
        return "rate limited, try again later"
    return f"unexpected status {status}"


def check_api_key(
    action: Action, auth_methods: list[AuthMethod], credentials: Credentials, client: httpx.Client
) -> CheckResult:
    target = f"GET {action.base_url}{action.path}"
    try:
        response = send(build_request(action, {}, auth_methods, credentials), client)
    except InvocationError as exc:
        return CheckResult(False, None, str(exc), target)
    except BlockedURL as exc:
        return CheckResult(False, None, str(exc), target)
    except httpx.HTTPError as exc:
        return CheckResult(False, None, f"network error: {exc.__class__.__name__}", target)
    except ValueError as exc:  # a header or URL httpx cannot send; the message never holds the value
        return CheckResult(False, None, f"cannot send this request: {exc.__class__.__name__}", target)
    if response.is_success and not is_data(response):
        return CheckResult(False, response.status_code, "the answer is an HTML page, not API data", target)
    ok = is_data(response)
    return CheckResult(ok, response.status_code, "connected" if ok else explain(response.status_code), target)


# -- browser session ----------------------------------------------------------------


ANSI_C_QUOTED = re.compile(r"\$'((?:[^'\\]|\\.)*)'")


def _ansi_c(match: re.Match[str]) -> str:
    """bash $'...' strings (Firefox and Chrome use them when a value has non-ASCII text)
    -> a normal single-quoted string. \\xHH escapes are UTF-8 bytes."""
    raw = match.group(1).encode("latin-1", "backslashreplace")
    value = raw.decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")
    return shlex.quote(value)


def parse_curl(text: str) -> CopiedRequest:
    """Parse "Copy as cURL" (bash / POSIX) from Chrome, Edge or Firefox."""
    text = text.strip().replace("\\\n", " ")
    text = ANSI_C_QUOTED.sub(_ansi_c, text)
    try:
        args = shlex.split(text)
    except ValueError as exc:
        raise CurlError(f"cannot read this cURL command: {exc}") from None
    if not args or args[0] != "curl":
        raise CurlError("paste a command that starts with curl (DevTools > Network > Copy > Copy as cURL (bash))")
    method, url, headers, has_body = None, None, {}, False
    it = iter(args[1:])
    for arg in it:
        if arg in ("-H", "--header"):
            name, _, value = next(it, "").partition(":")
            headers[name.strip().lower()] = value.strip()
        elif arg in ("-b", "--cookie"):
            headers["cookie"] = next(it, "")
        elif arg in ("-X", "--request"):
            method = next(it, "").upper()
        elif arg in ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--json"):
            next(it, None)
            has_body = True
        elif arg.startswith("http://") or arg.startswith("https://"):
            url = arg
    if url is None:
        raise CurlError("no URL found in the cURL command")
    return copied_request(method or ("POST" if has_body else "GET"), url, headers)


def copied_request(method: str, url: str, headers: dict[str, str]) -> CopiedRequest:
    """Keep only what signs the user in (cookies, auth headers) and the browser context.
    Used for a pasted cURL and for a request seen in the sign-in window."""
    # HTTP/2 pseudo-headers (`:authority`, `:path`...) are not headers: a browser reports them, cURL drops them
    headers = {k.lower(): v for k, v in headers.items() if not k.startswith(":")}
    cookies = {}
    for part in headers.pop("cookie", "").split(";"):
        name, _, value = part.strip().partition("=")
        if name and value:
            cookies[name] = value
    return CopiedRequest(
        method=method.upper(),
        url=url,
        cookies=cookies,
        session_headers={k: v for k, v in headers.items() if SESSION_HEADER.search(k)},
        context_headers={k: v for k, v in headers.items() if k in CONTEXT_HEADERS},
    )


def is_data(response: httpx.Response) -> bool:
    """A 2xx answer with data, not an HTML page: web apps answer 200 with their HTML shell
    for almost any path, signed in or not, so a 200 alone proves nothing."""
    return 200 <= response.status_code < 300 and "html" not in response.headers.get("content-type", "")


def check_session(url: str, cookies: dict[str, str], headers: dict[str, str], client: httpx.Client) -> CheckResult:
    """The copied request must return data with the session, and must NOT without it:
    only then do we know the cookies and headers are what signs the user in."""
    target = f"GET {url.split('?')[0]}"
    cookie_header = "; ".join(f"{k}={v}" for k, v in cookies.items())
    context = {k: v for k, v in headers.items() if k in CONTEXT_HEADERS}
    try:
        signed_in = client.get(url, headers=utf8_headers({**headers, "Cookie": cookie_header}), follow_redirects=False)
        if not is_data(signed_in):
            detail = "the answer is an HTML page, not data: copy a Fetch/XHR request" if signed_in.is_success else None
            return CheckResult(False, signed_in.status_code, detail or explain(signed_in.status_code), target)
        # the signed-in answer can set cookies (a refreshed session) and httpx keeps them in its jar:
        # drop them, or the "anonymous" request would be signed in too
        client.cookies.clear()
        anonymous = client.get(url, headers=utf8_headers(context), follow_redirects=False)
        client.cookies.clear()
    except BlockedURL as exc:
        return CheckResult(False, None, str(exc), target)
    except httpx.HTTPError as exc:
        return CheckResult(False, None, f"network error: {exc.__class__.__name__}", target)
    except ValueError as exc:  # a header or URL httpx cannot send; the message never holds the value
        return CheckResult(False, None, f"cannot send this request: {exc.__class__.__name__}", target)
    if is_data(anonymous):
        detail = "this request also works without signing in: copy one that needs your login"
        return CheckResult(False, signed_in.status_code, detail, target)
    return CheckResult(True, signed_in.status_code, "connected", target)
