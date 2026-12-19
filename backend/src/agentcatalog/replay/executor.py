"""The generic executor: one catalog action + inputs -> one HTTP call (httpx), no browser.

The same code runs public actions (API key) and private actions (the signed-in session):
the action says where to send the request and which credential it needs (`invocation.py`).

Safety, in this order, before anything is sent:
1. an action that changes data (`effect` write/delete) runs only with `confirmed=True`;
2. inputs are validated against the action's input schema;
3. the request may only go to the product's own domain (credentials never leave it),
   and the client checks every address is public (`url_guard`);
4. credentials are added last and never appear in results or evidence.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from jsonschema import Draft202012Validator

from agentcatalog.catalog.invocation import (
    Credentials,
    InvocationError,
    PreparedRequest,
    build_request,
    send,
)
from agentcatalog.catalog.model import Action, AuthMethod, Parameter
from agentcatalog.connections.probe import explain
from agentcatalog.discovery.spec_finder import registrable_domain
from agentcatalog.discovery.url_guard import BlockedURL

Route = Literal["public", "private"]
Outcome = Literal[
    "ok",
    "needs_confirmation",
    "invalid_input",
    "no_credentials",
    "blocked",
    "not_signed_in",
    "auth_failed",
    "http_error",
    "timeout",
    "network_error",
]
# outcomes where nothing was sent to the product
NOT_SENT: set[str] = {"needs_confirmation", "invalid_input", "no_credentials", "blocked"}
RETRY_STATUS = {429, 502, 503, 504}
MAX_RETRY_WAIT = 5.0
MAX_TEXT = 2000
ClientFactory = Callable[[], httpx.Client]


@dataclass
class Call:
    """One HTTP call: what was sent (credentials included, memory only) and what came back."""

    request: PreparedRequest
    status: int | None = None
    content_type: str = ""
    body: Any = None  # parsed JSON, or text cut to MAX_TEXT
    duration_ms: int = 0
    attempts: int = 1


@dataclass
class Result:
    action_id: str
    route: Route
    outcome: Outcome
    message: str
    call: Call | None = None
    schema_problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.outcome == "ok"

    @property
    def sent(self) -> bool:
        return self.call is not None and self.outcome not in NOT_SENT


def private_variant(action: Action) -> Action:
    """A `both` action called the way the web app calls it: its private endpoint, with the
    session. Only path values are sent: the web app's own query and body fields are not
    known well enough to send the public inputs there."""
    endpoint = action.replay_hints.get("private_endpoint") or {}
    path = endpoint.get("path", "")
    names = re.findall(r"\{([^}]+)\}", path)
    return action.model_copy(
        update={
            "visibility": "private",
            "base_url": endpoint.get("base_url", ""),
            "path": path,
            "auth": ["session"],
            "parameters": [Parameter(name=n, location="path", required=True, schema={"type": "string"}) for n in names],
            "request_body": None,
            "responses": {},
        }
    )


def _has_credentials(action: Action, methods: dict[str, AuthMethod], credentials: Credentials) -> bool:
    for auth_id in action.auth:
        method = methods.get(auth_id)
        if method is None:
            continue
        if method.kind == "session" and credentials.session_cookies:
            return True
        if method.kind != "session" and auth_id in credentials.api_keys:
            return True
    return not action.auth


def _response_schema(action: Action, status: int) -> dict[str, Any] | None:
    for key in (str(status), f"{str(status)[0]}XX", "default"):
        response = action.responses.get(key)
        if response and response.content:
            return next(iter(response.content.values()))
    return None


def schema_problems(action: Action, status: int, body: Any) -> list[str]:
    """Does the answer look like the catalog says? Reported, not fatal: specs are not always exact."""
    schema = _response_schema(action, status)
    if schema is None or body is None or isinstance(body, str):
        return []
    try:
        errors = sorted(Draft202012Validator(schema).iter_errors(body), key=lambda e: list(e.absolute_path))
    except Exception as exc:  # a schema jsonschema cannot read must not hide the result
        return [f"response schema not checked: {exc.__class__.__name__}"]
    return [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message[:200]}" for e in errors[:5]]


def _body(response: httpx.Response) -> tuple[str, Any]:
    content_type = response.headers.get("content-type", "").split(";")[0].strip()
    if not response.content:
        return content_type, None
    if "json" in content_type:
        try:
            return content_type, response.json()
        except ValueError:
            pass
    return content_type, response.text[:MAX_TEXT]


class Executor:
    def __init__(
        self,
        product_url: str,
        auth_methods: list[AuthMethod],
        credentials: Credentials,
        client_factory: ClientFactory,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.domain = registrable_domain(product_url)
        self.methods = {m.id: m for m in auth_methods}
        self.credentials = credentials
        self.client_factory = client_factory
        self.sleep = sleep

    # -- which endpoint ------------------------------------------------------------

    def resolve(self, action: Action, route: Route | None = None) -> tuple[Action, Route]:
        """public/private actions have one way to run. A `both` action runs through the public
        API when we have its credential, else through the web app with the session."""
        has_private = bool(action.replay_hints.get("private_endpoint"))
        if action.visibility == "public" or (action.visibility == "both" and not has_private):
            return action, "public"
        if action.visibility == "private":
            return action, "private"
        if route is None:
            route = "public" if _has_credentials(action, self.methods, self.credentials) else "private"
        return (action, "public") if route == "public" else (private_variant(action), "private")

    def _on_product(self, url: str) -> bool:
        host = urlsplit(url).hostname or ""
        return host == self.domain or host.endswith("." + self.domain)

    # -- run ----------------------------------------------------------------------

    def run(
        self, action: Action, inputs: dict[str, Any] | None = None, route: Route | None = None, confirmed: bool = False
    ) -> Result:
        target, route = self.resolve(action, route)
        inputs = inputs or {}

        def stop(outcome: Outcome, message: str, request: PreparedRequest | None = None) -> Result:
            return Result(action.id, route, outcome, message, Call(request) if request else None)

        if action.effect != "read" and not confirmed:
            return stop("needs_confirmation", f"{action.name} changes data ({action.effect}): confirm to run it")
        if not _has_credentials(target, self.methods, self.credentials):
            if action.visibility == "both":  # neither route has credentials: either one would do
                need = "an API key or a signed-in session"
            else:
                need = "a signed-in session" if route == "private" else f"one of: {', '.join(target.auth)}"
            return stop("no_credentials", f"not connected: {action.id} needs {need} (connect it in Connections)")
        try:
            request = build_request(target, inputs, list(self.methods.values()), self.credentials)
        except InvocationError as exc:
            return stop("invalid_input", str(exc))
        if not self._on_product(request.url):
            return stop("blocked", f"{urlsplit(request.url).hostname} is not part of {self.domain}", request)
        return self._send(target, route, request)

    def _send(self, action: Action, route: Route, request: PreparedRequest) -> Result:
        call = Call(request)
        started = time.monotonic()
        retry_allowed = action.method in ("GET", "HEAD")  # only safe calls are sent twice
        try:
            with self.client_factory() as client:
                while True:
                    try:
                        response = send(request, client)
                    except httpx.TimeoutException:
                        if retry_allowed and call.attempts == 1:
                            call.attempts += 1
                            continue
                        raise
                    if retry_allowed and call.attempts == 1 and response.status_code in RETRY_STATUS:
                        call.attempts += 1
                        self.sleep(self._wait(response))
                        continue
                    break
        except BlockedURL as exc:
            return Result(action.id, route, "blocked", str(exc), call)
        except httpx.TimeoutException:
            call.duration_ms = int((time.monotonic() - started) * 1000)
            return Result(action.id, route, "timeout", f"no answer in time ({call.attempts} attempts)", call)
        except httpx.HTTPError as exc:
            return Result(action.id, route, "network_error", f"network error: {exc.__class__.__name__}", call)
        except ValueError as exc:  # a header httpx cannot send; the message never holds the value
            return Result(action.id, route, "invalid_input", f"cannot send this request: {exc.__class__.__name__}")
        call.duration_ms = int((time.monotonic() - started) * 1000)
        call.status = response.status_code
        call.content_type, call.body = _body(response)
        outcome, message = self._judge(route, response, call)
        problems = schema_problems(action, response.status_code, call.body) if outcome == "ok" else []
        return Result(action.id, route, outcome, message, call, problems)

    @staticmethod
    def _wait(response: httpx.Response) -> float:
        try:
            return min(float(response.headers.get("retry-after", "1")), MAX_RETRY_WAIT)
        except ValueError:
            return 1.0

    @staticmethod
    def _judge(route: Route, response: httpx.Response, call: Call) -> tuple[Outcome, str]:
        status = response.status_code
        if 200 <= status < 300:
            if "html" in call.content_type:  # web apps answer their HTML page when signed out
                return "not_signed_in", "the answer is an HTML page, not data: the session is probably expired"
            return "ok", f"HTTP {status}"
        if 300 <= status < 400:
            return ("not_signed_in" if route == "private" else "http_error"), explain(status)
        if status in (401, 403):
            return "auth_failed", explain(status)
        detail = _error_detail(call.body)
        return "http_error", f"HTTP {status}" + (f": {detail}" if detail else "")


def _error_detail(body: Any) -> str:
    """The product's own error message helps the agent fix its inputs."""
    if isinstance(body, dict):
        for key in ("message", "error", "detail", "code"):
            if isinstance(body.get(key), str):
                return body[key][:300]
    return ""
