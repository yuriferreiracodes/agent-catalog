"""Infer a JSON Schema from sample values seen in captured calls.

Only the shape is kept (types, properties, which keys are always there). Values are
not copied into the schema: they can be the user's personal data. One exception,
`add_examples`: control values, the fixed words a web app sends to choose what happens
(`"action": "CONTACT_DELETE"`). They are not personal, and an agent cannot guess them.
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
# keys whose values can be personal data or credentials (also used by redact.py)
SENSITIVE_KEY = re.compile(
    r"pass(word|wd)?|secret|token|auth|cookie|session|csrf|api_?key|^key$|email|e_mail|phone|mobile|sms|whatsapp|"
    r"(first|last|full|display|user|given|family|middle|nick|sur|account|contact)_?name$|address|street|city|locality|zip_?code|postal|^ip$|ip_?address|iban|card|ssn|birth|company|organi[sz]ation|"
    r"slug|owner|login|sender|signature",
    re.IGNORECASE,
)
# keys that hold text the user typed (a list name, a subject, a search term): never examples.
# By the key's last word: `searchTerm` is typed, `searchBy` chooses a field.
FREE_TEXT_KEY = re.compile(
    r"(name|title|subject|label|desc|description|text|message|content|comment|note|body|html|query|search|term|"
    r"keywords?|value)$|^q$",
    re.IGNORECASE,
)
# a control value: UPPER_CASE or lower_case words with _ . - between them.
# A capitalized word ("Maria") or text with spaces is never one: it can be a name. At most
# 3 digits: more is an id or a token ("user12345", "a1b2c3d4").
CONTROL_VALUE = re.compile(r"^(?!(.*\d){4})([A-Z][A-Z0-9]*([_.-][A-Z0-9]+)*|[a-z][a-z0-9]*([_.-][a-z0-9]+)*)$")
MAX_CONTROL = 40
MAX_EXAMPLES = 5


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


def is_control_value(value: str) -> bool:
    """`""` counts: an empty value the app sends on purpose (`"searchBy": ""`) is as hard to guess."""
    return value == "" or (len(value) <= MAX_CONTROL and bool(CONTROL_VALUE.match(value)))


def add_examples(schema: dict[str, Any], values: list[Any], hide: set[str] = frozenset(), depth: int = 0) -> None:
    """Add `examples` to the string fields of `schema` (in place): the control values seen in
    `values` (the samples the schema was inferred from). Skipped: fields whose key may hold
    personal data or typed text, values with a format (email, date, URL), and the `hide`
    values (the account owner's own words, from `redact.personal_values`)."""
    if depth >= MAX_DEPTH or not schema:
        return
    kinds = _types(schema)
    for name, child in schema.get("properties", {}).items():
        if not (SENSITIVE_KEY.search(name) or FREE_TEXT_KEY.search(name)):
            found = [v[name] for v in values if isinstance(v, dict) and name in v]
            add_examples(child, found, hide, depth + 1)
    if "array" in kinds and isinstance(schema.get("items"), dict):
        items = [i for v in values if isinstance(v, list) for i in v[:MAX_ITEMS]]
        add_examples(schema["items"], items, hide, depth + 1)
    if kinds == ["string"] and "format" not in schema:
        hidden = {h.casefold() for h in hide}
        seen = {v for v in values if isinstance(v, str) and is_control_value(v) and v.casefold() not in hidden}
        if seen:
            schema["examples"] = sorted(seen)[:MAX_EXAMPLES]
