"""Turn OpenAPI 3.x documents (and Swagger 2.0, read as 3.0 by `swagger2.py`) into catalog actions.

Rule: the spec is the source of truth for public actions. We never invent or
"improve" schemas here; we only

* inline `$ref`s so each action is self-contained (an agent reads one action and
  has everything it needs), keeping a `$recursive` marker where a schema refers
  back to itself;
* merge path-level and operation-level parameters, as OpenAPI says to;
* derive a few catalog fields (id, business name, read/write effect).
"""

from __future__ import annotations

import copy
import re
from dataclasses import replace
from typing import Any
from urllib.parse import urljoin, urlparse

from agentcatalog.catalog.model import (
    Action,
    AuthMethod,
    Parameter,
    RequestBody,
    Response,
    Source,
)
from agentcatalog.discovery.spec_finder import Emit, FoundSpec, noop
from agentcatalog.discovery.swagger2 import is_swagger2, to_openapi3

HTTP_METHODS = ("get", "post", "put", "patch", "delete")


class RefResolver:
    def __init__(self, document: dict[str, Any]):
        self.document = document

    def lookup(self, ref: str) -> Any:
        if not ref.startswith("#/"):
            raise ValueError(f"external $ref not supported: {ref}")
        node: Any = self.document
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            node = node[part]
        return node

    def inline(self, node: Any, stack: tuple[str, ...] = ()) -> Any:
        if isinstance(node, list):
            return [self.inline(item, stack) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node and isinstance(node["$ref"], str):
            ref = node["$ref"]
            siblings = {k: v for k, v in node.items() if k != "$ref"}
            if ref in stack:
                return {"$recursive": ref, **self.inline(siblings, stack)}
            target = self.inline(copy.deepcopy(self.lookup(ref)), stack + (ref,))
            if siblings and isinstance(target, dict):
                # OAS 3.1 allows siblings next to $ref (description, nullable...)
                target = {**target, **self.inline(siblings, stack)}
            return target
        return {k: self.inline(v, stack) for k, v in node.items()}


def slugify(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def action_id(method: str, path: str, operation: dict[str, Any]) -> str:
    if operation.get("operationId"):
        return slugify(operation["operationId"])
    return slugify(f"{method}_{path}")


def effect_of(method: str) -> str:
    return {"get": "read", "delete": "delete"}.get(method.lower(), "write")


def auth_methods_from(document: dict[str, Any]) -> list[AuthMethod]:
    methods = []
    for key, scheme in document.get("components", {}).get("securitySchemes", {}).items():
        methods.append(
            AuthMethod(
                id=key,
                kind=scheme.get("type", "apiKey"),
                location=scheme.get("in", scheme.get("scheme", "")),
                name=scheme.get("name", ""),
                description=scheme.get("description", ""),
            )
        )
    return methods


def _parameters(resolver: RefResolver, path_item: dict[str, Any], operation: dict[str, Any]) -> list[Parameter]:
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in path_item.get("parameters", []) + operation.get("parameters", []):
        param = resolver.inline(raw)
        merged[(param["name"], param["in"])] = param  # operation-level wins
    return [
        Parameter(
            name=p["name"],
            location=p["in"],
            required=bool(p.get("required", p["in"] == "path")),
            description=p.get("description", ""),
            schema=p.get("schema", {}),
        )
        for p in merged.values()
    ]


def _content(resolver: RefResolver, content: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    return {media: resolver.inline(body.get("schema", {})) for media, body in (content or {}).items()}


def base_url_of(spec: FoundSpec) -> str:
    """First server URL, with default values for `{variables}`. A relative server
    URL (e.g. "/v3") is relative to where the spec was downloaded."""
    servers = spec.document.get("servers") or [{"url": ""}]
    server = servers[0]
    url = server.get("url", "")
    for name, variable in (server.get("variables") or {}).items():
        url = url.replace("{" + name + "}", str(variable.get("default", "")))
    return urljoin(spec.url, url).rstrip("/") if not urlparse(url).scheme else url.rstrip("/")


def _action_from_operation(
    spec: FoundSpec, resolver: RefResolver, base_url: str, path: str, method: str, path_item: dict[str, Any]
) -> Action:
    doc = spec.document
    op = path_item[method]
    body = None
    if "requestBody" in op:
        rb = resolver.inline(op["requestBody"])
        content = _content(resolver, rb.get("content"))
        body = RequestBody(
            required=bool(rb.get("required", False)),
            description=rb.get("description", ""),
            content_type=next(iter(content), "application/json"),
            content=content,
        )
    responses = {}
    for status, raw_resp in op.get("responses", {}).items():
        resp = resolver.inline(raw_resp)
        responses[str(status)] = Response(
            description=resp.get("description", ""),
            content=_content(resolver, resp.get("content")),
        )
    security = op.get("security", doc.get("security"))
    scheme_ids = list(doc.get("components", {}).get("securitySchemes", {}).keys())
    return Action(
        id=action_id(method, path, op),
        name=op.get("summary") or f"{method.upper()} {path}",
        description=op.get("description", ""),
        category=(op.get("tags") or ["general"])[0],
        visibility="public",
        effect=effect_of(method),
        method=method.upper(),
        base_url=base_url,
        path=path,
        auth=sorted({k for req in security for k in req}) if security else scheme_ids,
        parameters=_parameters(resolver, path_item, op),
        request_body=body,
        responses=responses,
        deprecated=bool(op.get("deprecated", False)),
        sources=[Source(kind="openapi", ref=spec.url, operation_id=op.get("operationId"))],
    )


def extract_actions(spec: FoundSpec, emit: Emit = noop) -> list[Action]:
    """One action per operation. An operation we cannot read (for example a `$ref` to
    another file) is skipped and reported, so one bad operation never stops discovery."""
    resolver = RefResolver(spec.document)
    base_url = base_url_of(spec)
    actions: list[Action] = []
    for path, raw_item in spec.document.get("paths", {}).items():
        try:
            path_item = resolver.inline(raw_item) if "$ref" in raw_item else raw_item
        except (ValueError, KeyError, TypeError) as exc:
            emit("skipped", f"{path}: cannot read path item ({exc})")
            continue
        for method in HTTP_METHODS:
            if method not in path_item:
                continue
            try:
                actions.append(_action_from_operation(spec, resolver, base_url, path, method, path_item))
            except (ValueError, KeyError, TypeError) as exc:  # pydantic ValidationError is a ValueError
                emit("skipped", f"{method.upper()} {path}: {exc.__class__.__name__}: {str(exc)[:200]}")
    return actions


def is_openapi3(spec: FoundSpec) -> bool:
    return str(spec.document.get("openapi", "")).startswith("3.")


def merge_public(specs: list[FoundSpec], emit: Emit = noop) -> tuple[list[Action], list[AuthMethod]]:
    """Merge actions from several specs. The same (method, path) declared twice is
    kept once; the later source is recorded so the overlap is visible."""
    by_key: dict[tuple[str, str], Action] = {}
    auth: dict[str, AuthMethod] = {}
    for spec in specs:
        if is_swagger2(spec.document):
            # another shape (no requestBody/content): read as 3.0, every value moved, nothing invented
            emit("convert", f"{spec.url}: Swagger/OpenAPI {spec.version}, read as OpenAPI 3.0")
            spec = replace(spec, document=to_openapi3(spec.document))
        if not is_openapi3(spec):
            emit("skipped", f"{spec.url}: Swagger/OpenAPI {spec.version} is not supported (only 2.0 and 3.x)")
            continue
        for method in auth_methods_from(spec.document):
            auth.setdefault(method.id, method)
        for action in extract_actions(spec, emit):
            key = (action.method, action.path)
            if key in by_key:
                by_key[key].sources += action.sources
            else:
                by_key[key] = action
    actions = sorted(by_key.values(), key=lambda a: (a.category, a.path, a.method))
    # ids must be unique for the agent to address actions
    seen: dict[str, int] = {}
    for action in actions:
        if action.id in seen:
            seen[action.id] += 1
            action.id = f"{action.id}_{seen[action.id]}"
        else:
            seen[action.id] = 0
    return actions, list(auth.values())
