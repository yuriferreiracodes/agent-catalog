"""The verifier's own reading of a Swagger / OpenAPI 2.0 document (independent of `discovery/swagger2.py`).

`OperationCheck` compares with OpenAPI 3 shapes, so each 2.0 operation is shown in that shape here. Schemas
keep their 2.0 `$ref`s (`#/definitions/...`) and the walker follows them in the original document, so no schema
is rewritten: only where a value lives changes (a body parameter is the request body, a response schema is its
content, `host` + `basePath` is the server). Parameter and response `$ref`s are followed at once, because
their 2.0 shape differs.
"""

from __future__ import annotations

from typing import Any

PARAM_SCHEMA_FIELDS = {
    "type", "format", "items", "enum", "default", "maximum", "minimum", "exclusiveMaximum", "exclusiveMinimum",
    "maxLength", "minLength", "pattern", "maxItems", "minItems", "uniqueItems", "multipleOf",
}  # fmt: skip
OPERATIONS = ("get", "post", "put", "patch", "delete", "head", "options")
# where OpenAPI 3 keeps what 2.0 keeps under `#/definitions/` (the catalog's `$recursive` markers use it)
REF_IN_3 = {"#/definitions/": "#/components/schemas/"}


def is_v2(document: dict[str, Any]) -> bool:
    return str(document.get("swagger", "")).startswith("2.")


def same_ref(catalog_ref: str, official_ref: str) -> bool:
    if catalog_ref == official_ref:
        return True
    return any(
        official_ref.startswith(v2) and catalog_ref == v3 + official_ref[len(v2) :] for v2, v3 in REF_IN_3.items()
    )


class View:
    def __init__(self, document: dict[str, Any]):
        self.doc = document
        self.consumes: list[str] = document.get("consumes") or []
        self.produces: list[str] = document.get("produces") or []

    def follow(self, node: dict[str, Any]) -> dict[str, Any]:
        while isinstance(node.get("$ref"), str):
            target: Any = self.doc
            for part in node["$ref"].removeprefix("#/").split("/"):
                target = target[part]
            node = target
        return node

    def parameter(self, raw: dict[str, Any]) -> dict[str, Any]:
        param = self.follow(raw)
        shown = {k: v for k, v in param.items() if k not in PARAM_SCHEMA_FIELDS and k != "collectionFormat"}
        schema = {k: v for k, v in param.items() if k in PARAM_SCHEMA_FIELDS}
        if schema:
            shown["schema"] = schema
        return shown

    def body(self, params: list[dict[str, Any]], consumes: list[str]) -> dict[str, Any] | None:
        body = [p for p in params if p.get("in") == "body"]
        if body:
            p = body[0]
            shown: dict[str, Any] = {
                "content": {m: {"schema": p.get("schema", {})} for m in consumes or ["application/json"]}
            }
            shown.update({k: p[k] for k in ("description", "required") if k in p})
            return shown
        form = [p for p in params if p.get("in") == "formData"]
        if not form:
            return None
        props: dict[str, Any] = {}
        for p in form:
            prop = {k: v for k, v in p.items() if k in PARAM_SCHEMA_FIELDS}
            if prop.get("type") == "file":
                prop = {"type": "string", "format": "binary"}
            if "description" in p:
                prop["description"] = p["description"]
            props[p["name"]] = prop
        schema: dict[str, Any] = {"type": "object", "properties": props}
        needed = [p["name"] for p in form if p.get("required")]
        if needed:
            schema["required"] = needed
        forms = [c for c in consumes if c in ("application/x-www-form-urlencoded", "multipart/form-data")]
        files = any(p.get("type") == "file" for p in form)
        media = forms[0] if forms else ("multipart/form-data" if files else "application/x-www-form-urlencoded")
        return {"content": {media: {"schema": schema}}, **({"required": True} if needed else {})}

    def response(self, raw: dict[str, Any], produces: list[str]) -> dict[str, Any]:
        resp = self.follow(raw)
        shown = {k: v for k, v in resp.items() if k not in ("schema", "examples", "headers")}
        if "schema" in resp:
            shown["content"] = {m: {"schema": resp["schema"]} for m in produces or ["application/json"]}
        return shown

    def operation(self, op: dict[str, Any], shared: list[dict[str, Any]]) -> dict[str, Any]:
        params = [self.follow(p) for p in shared + (op.get("parameters") or [])]
        produces = op.get("produces", self.produces)
        shown = {k: v for k, v in op.items() if k not in ("parameters", "responses", "consumes", "produces", "schemes")}
        plain = [self.parameter(p) for p in params if p.get("in") not in ("body", "formData")]
        if plain:
            shown["parameters"] = plain
        body = self.body(params, op.get("consumes", self.consumes))
        if body is not None:
            shown["requestBody"] = body
        shown["responses"] = {str(c): self.response(r, produces) for c, r in (op.get("responses") or {}).items()}
        return shown


def as_v3(document: dict[str, Any]) -> dict[str, Any]:
    """The document with its paths, servers and security schemes where OpenAPI 3 keeps them."""
    view = View(document)
    paths: dict[str, Any] = {}
    for path, item in (document.get("paths") or {}).items():
        shared = item.get("parameters") or []
        paths[path] = {m: view.operation(item[m], shared) for m in OPERATIONS if m in item}
    host = document.get("host")
    scheme = (document.get("schemes") or ["https"])[0]
    server = f"{scheme}://{host}{document.get('basePath', '')}" if host else document.get("basePath") or "/"
    schemes = document.get("securityDefinitions") or {}
    return {
        **document,
        "paths": paths,
        "servers": [{"url": server}],
        "components": {"securitySchemes": schemes},
    }
