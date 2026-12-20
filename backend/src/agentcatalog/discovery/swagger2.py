"""Read a Swagger / OpenAPI 2.0 document as OpenAPI 3.0, so the extractor has one shape to read.

Many products still publish 2.0. Nothing is invented: every value is moved to where OpenAPI 3 keeps it.

* `host` + `basePath` + `schemes` -> `servers`;
* `definitions`, `parameters`, `responses`, `securityDefinitions` -> `components/...` (and every `$ref`);
* a `body` parameter -> `requestBody` (media types from `consumes`), `formData` parameters -> a form body;
* a parameter's `type`, `format`, `items`, `enum`... -> its `schema`;
* a response `schema` -> `content` (media types from `produces`).

The verifier reads 2.0 with its own code (`verify/swagger2.py`), never this one, so a bug here shows up as a
mismatch.
"""

from __future__ import annotations

import copy
from typing import Any

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
SCHEMA_KEYS = (
    "type", "format", "items", "enum", "default", "maximum", "minimum", "exclusiveMaximum", "exclusiveMinimum",
    "maxLength", "minLength", "pattern", "maxItems", "minItems", "uniqueItems", "multipleOf",
)  # fmt: skip
REFS = {
    "#/definitions/": "#/components/schemas/",
    "#/parameters/": "#/components/parameters/",
    "#/responses/": "#/components/responses/",
}
FORM_TYPES = ("application/x-www-form-urlencoded", "multipart/form-data")


def is_swagger2(document: dict[str, Any]) -> bool:
    return str(document.get("swagger", "")).startswith("2.")


def _refs(node: Any) -> Any:
    if isinstance(node, list):
        return [_refs(n) for n in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key == "$ref" and isinstance(value, str):
            for old, new in REFS.items():
                if value.startswith(old):
                    value = new + value[len(old) :]
        out[key] = _refs(value)
    return out


def _parameter(param: dict[str, Any]) -> dict[str, Any]:
    """A non-body 2.0 parameter: its schema keys go into `schema`; `collectionFormat` has no 3.0 twin."""
    if "$ref" in param:
        return param
    moved = {k: v for k, v in param.items() if k not in SCHEMA_KEYS and k != "collectionFormat"}
    schema = {k: param[k] for k in SCHEMA_KEYS if k in param}
    return {**moved, "schema": schema} if schema else moved


def _form_body(params: list[dict[str, Any]], consumes: list[str]) -> dict[str, Any]:
    media = next((c for c in consumes if c in FORM_TYPES), None)
    if media is None:
        media = "multipart/form-data" if any(p.get("type") == "file" for p in params) else FORM_TYPES[0]
    properties = {}
    for p in params:
        schema = {k: p[k] for k in SCHEMA_KEYS if k in p}
        if schema.get("type") == "file":
            schema = {"type": "string", "format": "binary"}
        if p.get("description"):
            schema["description"] = p["description"]
        properties[p["name"]] = schema
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    required = [p["name"] for p in params if p.get("required")]
    if required:
        schema["required"] = required
    return {"content": {media: {"schema": schema}}, **({"required": True} if required else {})}


def _operation(op: dict[str, Any], consumes: list[str], produces: list[str]) -> dict[str, Any]:
    out = {k: v for k, v in op.items() if k not in ("parameters", "responses", "consumes", "produces", "schemes")}
    consumes, produces = op.get("consumes", consumes), op.get("produces", produces)
    params = op.get("parameters", [])
    body = next((p for p in params if p.get("in") == "body"), None)
    form = [p for p in params if p.get("in") == "formData"]
    rest = [_parameter(p) for p in params if p.get("in") not in ("body", "formData")]
    if rest:
        out["parameters"] = rest
    if body is not None:
        request: dict[str, Any] = {
            "content": {m: {"schema": body.get("schema", {})} for m in consumes or ["application/json"]}
        }
        if body.get("description"):
            request["description"] = body["description"]
        if body.get("required"):
            request["required"] = True
        out["requestBody"] = request
    elif form:
        out["requestBody"] = _form_body(form, consumes)
    out["responses"] = {str(code): _response(r, produces) for code, r in (op.get("responses") or {}).items()}
    return out


def _response(response: dict[str, Any], produces: list[str]) -> dict[str, Any]:
    if "$ref" in response:
        return response
    out = {k: v for k, v in response.items() if k not in ("schema", "examples", "headers")}
    if "schema" in response:
        out["content"] = {m: {"schema": response["schema"]} for m in produces or ["application/json"]}
    return out


def _security_scheme(scheme: dict[str, Any]) -> dict[str, Any]:
    kind = scheme.get("type")
    if kind == "basic":
        return {
            "type": "http",
            "scheme": "basic",
            **({"description": scheme["description"]} if "description" in scheme else {}),
        }
    return scheme  # apiKey keeps its shape; oauth2 flows are kept as given


def to_openapi3(document: dict[str, Any]) -> dict[str, Any]:
    doc = _refs(copy.deepcopy(document))
    consumes, produces = doc.get("consumes", []), doc.get("produces", [])
    schemes = doc.get("schemes") or ["https"]
    host, base = doc.get("host", ""), doc.get("basePath", "")
    server = f"{schemes[0]}://{host}{base}" if host else base or "/"
    paths = {}
    for path, item in (doc.get("paths") or {}).items():
        new_item = {k: v for k, v in item.items() if k not in HTTP_METHODS and k != "parameters"}
        if item.get("parameters"):
            new_item["parameters"] = [
                _parameter(p) for p in item["parameters"] if p.get("in") not in ("body", "formData")
            ]
        for method in HTTP_METHODS:
            if method in item:
                op = item[method]
                # path-level body/form parameters apply to every operation of the path
                shared = [p for p in item.get("parameters", []) if p.get("in") in ("body", "formData")]
                new_item[method] = _operation(
                    {**op, "parameters": shared + op.get("parameters", [])}, consumes, produces
                )
        paths[path] = new_item
    components = {
        "schemas": doc.get("definitions", {}),
        "parameters": {k: _parameter(p) for k, p in (doc.get("parameters") or {}).items()},
        "responses": {k: _response(r, produces) for k, r in (doc.get("responses") or {}).items()},
        "securitySchemes": {k: _security_scheme(s) for k, s in (doc.get("securityDefinitions") or {}).items()},
    }
    out = {k: v for k, v in doc.items() if k not in (
        "swagger", "host", "basePath", "schemes", "consumes", "produces", "paths", "definitions", "parameters",
        "responses", "securityDefinitions",
    )}  # fmt: skip
    return {"openapi": "3.0.3", **out, "servers": [{"url": server}], "paths": paths, "components": components}
