"""Redacted captures: the evidence file for each private action.

A capture proves the web app really made the call, so it keeps the shape of the
request and answer. It never keeps credentials or personal data:

* headers: cookies dropped, auth/csrf/token headers become *** (`scrub_headers`);
* values under sensitive keys (password, token, email, phone, a person's name...) become ***;
  an item's own `name` (a list, a folder) stays, so a reader can see which item was used,
  unless the object is a person (it also has an email, a phone or a first name...);
* any string that looks like an email, phone, token or IP becomes ***;
* every known secret (vault, capture cookies) is replaced again as a last step;
* long lists are cut to a few items.

`verify.evidence_scan` checks the result before it is committed.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from agentcatalog.connections.secrets import REDACTED, redactor, scrub_headers
from agentcatalog.discovery.capture import Exchange
from agentcatalog.discovery.endpoints import SAFE_EXAMPLE, Endpoint

MAX_LIST = 3
MAX_STRING = 200
MAX_SAMPLES = 2
CUT_MARK = re.compile(r"^\.\.\. \d+ more$")
SENSITIVE_KEY = re.compile(
    r"pass(word|wd)?|secret|token|auth|cookie|session|csrf|api_?key|^key$|email|e_mail|phone|mobile|sms|whatsapp|"
    r"(first|last|full|display|user|given|family|middle|nick|sur|account|contact)_?name$|address|street|city|locality|zip_?code|postal|^ip$|ip_?address|iban|card|ssn|birth|company|organi[sz]ation|"
    r"slug|owner|login|sender|signature",
    re.IGNORECASE,
)
# keys whose values identify the user or their company: these values are then hidden
# everywhere in the capture, also inside other texts (a slug, a page title, a URL)
PERSON_KEY = re.compile(
    r"e-?mail|(given|family|first|last|full|display|user|from|company|organi[sz]ation|account)_?name|"
    r"^company$|^organi[sz]ation$|login|sender|owner|phone|mobile",
    re.IGNORECASE,
)
MIN_PERSONAL = 4
SENSITIVE_VALUE = re.compile(
    r"""^(
        [^@\s]+@[^@\s]+\.[a-z]{2,}                     # email
      | \+?[\d\s().-]{8,}                              # phone
      | eyJ[\w-]+\.[\w-]+\.[\w-]*                      # JWT
      | [0-9a-f]{24,}                                  # long hex token
      | [A-Za-z0-9+/_=.-]{32,}                         # long base64 token
      | \d{1,3}(\.\d{1,3}){3}                          # IPv4
    )$""",
    re.IGNORECASE | re.VERBOSE,
)
# the same things inside a longer text (a token in a link, an email in a sentence or a URL path)
EMBEDDED = re.compile(
    r"[^@\s/?&=\"']+@[^@\s/?&=\"']+\.[a-z]{2,}"  # email
    r"|eyJ[\w-]+\.[\w-]+\.[\w-]*"  # JWT
    r"|[0-9a-f]{24,}"  # hex token
    r"|(?=[A-Za-z0-9+_-]*\d)(?=[A-Za-z0-9+_-]*[A-Za-z])[A-Za-z0-9+_-]{24,}",  # letters + digits token
    re.IGNORECASE,
)
KEEP_RESPONSE_HEADERS = {"content-type"}
PAGING_KEY = re.compile(r"^(limit|offset|page|per_?page|page_?size|size|skip|take|top|start)$", re.IGNORECASE)
PAGING_VALUE = re.compile(r"^\d{1,6}$")


def _is_person(value: dict[str, Any]) -> bool:
    """An object about a person: its bare `name` is the person's name."""
    return any(PERSON_KEY.search(k) or SENSITIVE_KEY.search(k) and re.search("name", k, re.I) for k in value)


def redact_value(value: Any, key: str = "", hidden: bool = False) -> Any:
    """`hidden`: we are inside a sensitive object (an `address`, an `owner`...): every value
    in it is hidden, whatever its own key is (`{"address": {"locality": "..."}}`)."""
    hidden = hidden or bool(key and SENSITIVE_KEY.search(key))
    if hidden and not isinstance(value, dict | list | bool) and value is not None:
        return REDACTED
    if isinstance(value, dict):
        person = _is_person(value)
        return {k: redact_value(v, k, hidden or (person and k.lower() == "name")) for k, v in value.items()}
    if isinstance(value, list):
        if value and isinstance(value[-1], str) and CUT_MARK.match(value[-1]):  # already cut: keep the count
            return [redact_value(v, key, hidden) for v in value[:-1]] + [value[-1]]
        cut = [redact_value(v, key, hidden) for v in value[:MAX_LIST]]
        return cut + ([f"... {len(value) - MAX_LIST} more"] if len(value) > MAX_LIST else [])
    if isinstance(value, str):
        if SENSITIVE_VALUE.match(value.strip()):
            return REDACTED
        value = EMBEDDED.sub(REDACTED, value)
        return value if len(value) <= MAX_STRING else value[:MAX_STRING] + "..."
    return value


def redact_url(url: str) -> str:
    """Query values are kept only when they are plain words (`objectType=contact`) or small
    paging numbers (`limit=50`); tokens
    and emails in the path are hidden too (some apps put keys in the path)."""
    parts = urlsplit(url)
    path = EMBEDDED.sub(REDACTED, parts.path)

    def keep(key: str, value: str) -> bool:
        return bool(SAFE_EXAMPLE.match(value) or (PAGING_KEY.match(key) and PAGING_VALUE.match(value)))

    pairs = parse_qsl(parts.query, keep_blank_values=True)
    query = [(k, v if keep(k, v) else REDACTED) for k, v in pairs]
    return urlunsplit((parts.scheme, parts.netloc, path, urlencode(query, safe="*"), ""))


def personal_values(exchanges: list[Exchange]) -> set[str]:
    """Values under person keys in any captured call (the account owner's name, email,
    company...), plus the part of each email before the @ (often a username or slug)."""
    found: set[str] = set()

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value[:200]:
                walk(v, key)
        elif isinstance(value, str) and key and PERSON_KEY.search(key):
            text = value.strip()
            parts = [text, text.split("@")[0]] if "@" in text else [text]
            found.update(p for p in parts if len(p) >= MIN_PERSONAL)

    for exchange in exchanges:
        walk(exchange.request_body)
        walk(exchange.response_body)
        for name, value in exchange.query:
            walk({name: value})
    return found


def _hide(text: str, personal: set[str]) -> str:
    for value in sorted(personal, key=len, reverse=True):
        text = re.sub(re.escape(json.dumps(value)[1:-1]), REDACTED, text, flags=re.IGNORECASE)
    return text


def redact_exchange(exchange: Exchange, personal: set[str] | None = None) -> dict[str, Any]:
    headers = {k: v for k, v in scrub_headers(exchange.request_headers).items() if k != "cookie"}
    sample = {
        "request": {
            "method": exchange.method,
            "url": redact_url(exchange.url),
            "headers": dict(sorted(headers.items())),
            "body": redact_value(exchange.request_body),
        },
        "sent": exchange.sent,
    }
    if exchange.sent:
        sample["response"] = {
            "status": exchange.status,
            "headers": {k: v for k, v in exchange.response_headers.items() if k in KEEP_RESPONSE_HEADERS},
            "body": redact_value(exchange.response_body),
        }
    else:
        sample["response"] = None
        sample["note"] = "not sent: the recorder stops writes during auto-explore, so no data was changed"
    # last step: no known secret may survive anywhere (headers we did not expect, odd fields)
    text = _hide(redactor.redact(json.dumps(sample, ensure_ascii=False)), personal or set())
    return json.loads(text)


def redact_again(capture: dict[str, Any]) -> dict[str, Any]:
    """Apply today's rules to a stored capture (redaction is idempotent): a capture saved
    before a rule was added gets it on the next export."""
    for sample in capture.get("samples", []):
        for part in ("request", "response"):
            if isinstance(sample.get(part), dict) and "body" in sample[part]:
                sample[part]["body"] = redact_value(sample[part]["body"])
    return capture


def capture_record(
    endpoint: Endpoint, action_id: str, origin: str, captured_at: str, personal: set[str] | None = None
) -> dict[str, Any]:
    """The evidence file of one private action."""
    sent_first = sorted(endpoint.samples, key=lambda s: not s.sent)
    return {
        "action_id": action_id,
        "endpoint": f"{endpoint.method} {endpoint.base_url}{endpoint.path}",
        "captured_at": captured_at,
        "origin": origin,  # explore | har | record
        "calls_seen": len(endpoint.samples),
        "redacted": True,
        "samples": [redact_exchange(s, personal) for s in sent_first[:MAX_SAMPLES]],
    }
