"""Infer a JSON Schema from sample values seen in captured calls.

Only the shape is kept (types, properties, which keys are always there). Values are
never copied into the schema: they can be the user's personal data.
"""

from __future__ import annotations

import re
from typing import Any

MAX_DEPTH = 8
MAX_PROPERTIES = 200
MAX_ITEMS = 50
DATE_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.IGNORECASE)
URI = re.compile(r"^https?://", re.IGNORECASE)


def _string_format(value: str) -> str | None:
    if DATE_TIME.match(value):
        return "date-time"
    if DATE.match(value):
        return "date"
    if EMAIL.match(value):
        return "email"
    if URI.match(value):
        return "uri"
    return None


def infer(value: Any, depth: int = 0) -> dict[str, Any]:
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    if isinstance(value, str):
        fmt = _string_format(value)
        return {"type": "string", "format": fmt} if fmt else {"type": "string"}
    if depth >= MAX_DEPTH:
        return {}
    if isinstance(value, list):
        items = [infer(v, depth + 1) for v in value[:MAX_ITEMS]]
        return {"type": "array", "items": merge(items) if items else {}}
    if isinstance(value, dict):
        keys = list(value)[:MAX_PROPERTIES]
        return {
            "type": "object",
            "properties": {k: infer(value[k], depth + 1) for k in keys},
            "required": sorted(keys),
        }
    return {}


def _types(schema: dict[str, Any]) -> list[str]:
    kind = schema.get("type")
    return kind if isinstance(kind, list) else [kind] if kind else []


def merge(schemas: list[dict[str, Any]]) -> dict[str, Any]:
    """One schema that accepts every sample: union of types and properties; a key is
    required only if every object sample had it."""
    schemas = [s for s in schemas if s]
    if not schemas:
        return {}
    types = sorted({t for s in schemas for t in _types(s)})
    if "integer" in types and "number" in types:
        types.remove("integer")
    out: dict[str, Any] = {"type": types[0] if len(types) == 1 else types}

    formats = {s.get("format") for s in schemas if "string" in _types(s)}
    if len(formats) == 1 and None not in formats:
        out["format"] = formats.pop()

    objects = [s for s in schemas if "object" in _types(s)]
    if objects:
        names: list[str] = []
        for s in objects:
            names += [n for n in s.get("properties", {}) if n not in names]
        out["properties"] = {
            n: merge([s["properties"][n] for s in objects if n in s.get("properties", {})])
            for n in names[:MAX_PROPERTIES]
        }
        required = set.intersection(*(set(s.get("required", [])) for s in objects))
        out["required"] = sorted(required)

    arrays = [s for s in schemas if "array" in _types(s)]
    if arrays:
        out["items"] = merge([s.get("items", {}) for s in arrays])
    return out


def infer_many(values: list[Any]) -> dict[str, Any]:
    return merge([infer(v) for v in values])


def scalar_type(values: list[str]) -> str:
    """Type of a query or path value seen as text."""
    if values and all(re.fullmatch(r"-?\d+", v) for v in values):
        return "integer"
    if values and all(v.lower() in ("true", "false") for v in values):
        return "boolean"
    return "string"
