"""Invocation rules: how to turn an action + the agent's inputs into an HTTP request.

Rules (the same for public and private actions):

1. The agent sends ONE input object, grouped by where each value goes:
   `{"path": {...}, "query": {...}, "header": {...}, "body": ...}`.
   Grouping avoids name clashes (a query param and a body field can share a name).
2. Inputs are validated against `input_schema(action)` before anything is sent.
3. Path values are URL-encoded and put into the path template.
4. Credentials are never part of the action or the inputs. They are added at the end,
   from `Credentials`, following the action's auth methods.
5. Anything written to logs or evidence goes through `PreparedRequest.redacted()`.

Sending the request is the executor's job; this module only prepares it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx
from jsonschema import Draft202012Validator
from pydantic import BaseModel, Field, SecretStr

from agentcatalog.catalog.model import Action, AuthMethod

INPUT_GROUPS = ("path", "query", "header")
JSON_TYPES = ("application/json", "text/json")
FORM_TYPES = ("application/x-www-form-urlencoded",)
REDACTED = "***"
SENSITIVE_HEADERS = {"authorization", "cookie", "x-csrf-token", "x-xsrf-token", "api-key", "x-api-key"}


class InvocationError(ValueError):
    """The request cannot be built: bad inputs, missing credentials, unsupported body."""


class Credentials(BaseModel):
    """Secrets for one product, held in memory only.

    `api_keys` is keyed by auth method id (e.g. "api-key"). `session_*` is the signed-in
    browser session used by private actions.
    """

    api_keys: dict[str, SecretStr] = Field(default_factory=dict)
    session_cookies: dict[str, SecretStr] = Field(default_factory=dict)
    session_headers: dict[str, SecretStr] = Field(default_factory=dict)


@dataclass
class PreparedRequest:
    method: str
    url: str
    params: dict[str, str | list[str]] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    json: Any = None
    data: dict[str, Any] | None = None
    secret_params: set[str] = field(default_factory=set)

    def redacted(self) -> dict[str, Any]:
        """Safe to log or save as evidence: credentials replaced by ***."""
        return {
            "method": self.method,
            "url": self.url,
            "params": {k: REDACTED if k in self.secret_params else v for k, v in self.params.items()},
            "headers": {k: REDACTED if k.lower() in SENSITIVE_HEADERS else v for k, v in self.headers.items()},
            "json": self.json,
            "data": self.data,
        }


# -- schemas -----------------------------------------------------------------


def _param_schema(schema: dict[str, Any], description: str) -> dict[str, Any]:
    return {**schema, "description": description} if description and "description" not in schema else schema


def input_schema(action: Action) -> dict[str, Any]:
    """One JSON Schema for everything the agent must send. Used for tool definitions
    and to validate inputs."""
    properties: dict[str, Any] = {}
    required: list[str] = []
    for group in INPUT_GROUPS:
        params = [p for p in action.parameters if p.location == group]
        if not params:
            continue
        group_required = [p.name for p in params if p.required]
        properties[group] = {
            "type": "object",
            "properties": {p.name: _param_schema(p.schema_, p.description) for p in params},
            "required": group_required,
            "additionalProperties": False,
        }
        if group_required:
            required.append(group)
    if action.request_body is not None:
        body_schema = action.request_body.content.get(action.request_body.content_type, {})
        properties["body"] = _param_schema(body_schema, action.request_body.description)
        if action.request_body.required:
            required.append("body")
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


PLACEHOLDERS = {"string": "", "integer": 0, "number": 0, "boolean": False, "array": [], "object": {}}


def _example(schema: dict[str, Any], depth: int = 0) -> Any:
    """A value to start from: the spec's example, the first enum value, or a blank of the right
    type, with the required fields of objects filled in."""
    if "example" in schema:
        return schema["example"]
    if schema.get("enum"):
        return schema["enum"][0]
    for key in ("oneOf", "anyOf", "allOf"):
        options = [o for o in schema.get(key, []) if isinstance(o, dict) and set(o) - ANNOTATIONS]
        if options:
            return _example(options[0], depth)
    kind = schema.get("type")
    kind = next((k for k in kind if k != "null"), None) if isinstance(kind, list) else kind
    if (kind == "object" or "properties" in schema) and depth < 4:
        props = schema.get("properties", {})
        return {name: _example(props.get(name, {}), depth + 1) for name in schema.get("required", []) if name in props}
    return PLACEHOLDERS.get(kind or "", "")


def input_example(action: Action) -> dict[str, Any]:
    """The required inputs of an action, ready to fill in (for the UI's run form)."""
    example: dict[str, Any] = {}
    for group in INPUT_GROUPS:
        required = {p.name: _example(p.schema_) for p in action.parameters if p.location == group and p.required}
        if required:
            example[group] = required
    if action.request_body is not None:
        body = action.request_body.content.get(action.request_body.content_type, {})
        value = _example(body)
        example["body"] = {} if value == "" and "type" not in body else value  # unknown shape: most bodies are objects
    return example


def success_schema(action: Action) -> dict[str, Any] | None:
    """Schema of the first 2xx response with a body, to check what came back."""
    for status in sorted(action.responses):
        if status.startswith("2") and action.responses[status].content:
            return next(iter(action.responses[status].content.values()))
    return None


# -- building a request --------------------------------------------------------


ANNOTATIONS = {"description", "title", "example", "examples", "deprecated", "readOnly", "writeOnly", "$comment"}


def _loosen(schema: Any) -> Any:
    """Drop `oneOf`/`anyOf` lists whose options say nothing (only a description): some
    specs have them where a `$ref` could not be resolved. Every value matches all the
    empty options, so `oneOf` would refuse every input. The catalog keeps the spec as it is;
    only the check of the inputs ignores them."""
    if isinstance(schema, list):
        return [_loosen(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    out = {k: _loosen(v) for k, v in schema.items()}
    for key in ("oneOf", "anyOf"):
        options = out.get(key)
        if isinstance(options, list) and all(isinstance(o, dict) and set(o) <= ANNOTATIONS for o in options):
            del out[key]
    return out


def validate_inputs(action: Action, inputs: dict[str, Any]) -> None:
    validator = Draft202012Validator(_loosen(input_schema(action)))
    errors = sorted(validator.iter_errors(inputs), key=lambda e: list(e.absolute_path))
    if errors:
        lines = [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in errors[:5]]
        raise InvocationError(f"invalid inputs for {action.id}: " + "; ".join(lines))


def _fill_path(action: Action, values: dict[str, Any]) -> str:
    path = action.path
    for name, value in values.items():
        path = path.replace("{" + name + "}", quote(str(value), safe=""))
    if leftover := re.findall(r"\{([^}]+)\}", path):
        raise InvocationError(f"missing path values for {action.id}: {', '.join(leftover)}")
    return path


def _apply_auth(
    request: PreparedRequest, action: Action, auth_methods: list[AuthMethod], credentials: Credentials
) -> None:
    """Use the first auth method of the action that we have credentials for."""
    methods = {m.id: m for m in auth_methods}
    for auth_id in action.auth:
        method = methods.get(auth_id)
        if method is None:
            continue
        if method.kind == "session" and credentials.session_cookies:
            cookies = "; ".join(f"{k}={v.get_secret_value()}" for k, v in credentials.session_cookies.items())
            request.headers["Cookie"] = cookies
            request.headers.update({k: v.get_secret_value() for k, v in credentials.session_headers.items()})
            return
        secret = credentials.api_keys.get(auth_id)
        if secret is None:
            continue
        if method.kind == "apiKey" and method.location == "query":
            request.params[method.name] = secret.get_secret_value()
            request.secret_params.add(method.name)
        elif method.kind == "apiKey":
            request.headers[method.name] = secret.get_secret_value()
        elif method.kind in ("http", "oauth2", "openIdConnect"):
            request.headers["Authorization"] = f"Bearer {secret.get_secret_value()}"
        else:
            continue
        return
    if action.auth:
        raise InvocationError(f"no credentials for {action.id}; it needs one of: {', '.join(action.auth)}")


def build_request(
    action: Action,
    inputs: dict[str, Any],
    auth_methods: list[AuthMethod],
    credentials: Credentials,
) -> PreparedRequest:
    validate_inputs(action, inputs)
    request = PreparedRequest(
        method=action.method,
        url=action.base_url + _fill_path(action, inputs.get("path", {})),
        params={k: _query_value(v) for k, v in inputs.get("query", {}).items()},
        headers={"Accept": "application/json", **{k: str(v) for k, v in inputs.get("header", {}).items()}},
    )
    if "body" in inputs and action.request_body is not None:
        content_type = action.request_body.content_type
        if content_type in JSON_TYPES:
            request.json = inputs["body"]
        elif content_type in FORM_TYPES:
            request.data = inputs["body"]
        else:
            raise InvocationError(f"{action.id}: request body type {content_type} is not supported yet")
        request.headers["Content-Type"] = content_type
    _apply_auth(request, action, auth_methods, credentials)
    return request


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _query_value(value: Any) -> str | list[str]:
    """Arrays use the OpenAPI default (style=form, explode=true): ?ids=1&ids=2."""
    if isinstance(value, list):
        return [_scalar(v) for v in value]
    return _scalar(value)


def utf8_headers(headers: dict[str, str]) -> dict[str, bytes]:
    """Header values as UTF-8 bytes, like a browser sends them. httpx only takes ASCII
    text, and real session cookies can hold non-ASCII text (a date in Portuguese)."""
    return {k: v.encode("utf-8") for k, v in headers.items()}


def send(request: PreparedRequest, client: httpx.Client) -> httpx.Response:
    """Send a prepared request. Redirects are not followed: a redirect to a login page
    must be seen as 'not signed in', not as success."""
    return client.request(
        request.method,
        request.url,
        params=request.params,
        headers=utf8_headers(request.headers),
        json=request.json,
        data=request.data,
        follow_redirects=False,
    )
