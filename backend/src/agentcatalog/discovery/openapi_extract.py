"""Turn OpenAPI 3.x documents into catalog actions.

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
from typing import Any

from agentcatalog.catalog.model import (
    Action,
    AuthMethod,
    Parameter,
    RequestBody,
    Response,
    Source,
)
from agentcatalog.discovery.spec_finder import FoundSpec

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


def extract_actions(spec: FoundSpec) -> list[Action]:
    doc = spec.document
    resolver = RefResolver(doc)
    servers = doc.get("servers") or [{"url": ""}]
    base_url = servers[0]["url"].rstrip("/")
    global_security = doc.get("security")
    scheme_ids = list(doc.get("components", {}).get("securitySchemes", {}).keys())

    actions: list[Action] = []
    for path, raw_item in doc.get("paths", {}).items():
        path_item = resolver.inline(raw_item) if "$ref" in raw_item else raw_item
        for method in HTTP_METHODS:
            if method not in path_item:
                continue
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
            security = op.get("security", global_security)
            auth = sorted({k for req in security for k in req}) if security else scheme_ids
            actions.append(
                Action(
                    id=action_id(method, path, op),
                    name=op.get("summary") or f"{method.upper()} {path}",
                    description=op.get("description", ""),
                    category=(op.get("tags") or ["general"])[0],
                    visibility="public",
                    effect=effect_of(method),
                    method=method.upper(),
                    base_url=base_url,
                    path=path,
                    auth=auth,
                    parameters=_parameters(resolver, path_item, op),
                    request_body=body,
                    responses=responses,
                    deprecated=bool(op.get("deprecated", False)),
                    sources=[Source(kind="openapi", ref=spec.url, operation_id=op.get("operationId"))],
                )
            )
    return actions


def merge_public(specs: list[FoundSpec]) -> tuple[list[Action], list[AuthMethod]]:
    """Merge actions from several specs. The same (method, path) declared twice is
    kept once; the later source is recorded so the overlap is visible."""
    by_key: dict[tuple[str, str], Action] = {}
    auth: dict[str, AuthMethod] = {}
    for spec in specs:
        for method in auth_methods_from(spec.document):
            auth.setdefault(method.id, method)
        for action in extract_actions(spec):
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
