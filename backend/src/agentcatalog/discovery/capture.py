"""Captured network calls: read them from a HAR file (or the recorder) and keep only
the product's own API calls.

HAR (HTTP Archive) is the standard export of every browser's DevTools ("Save all as
HAR") and what the Playwright recorder writes, so one input format covers both ways
of capturing.

A HAR holds the user's cookies and tokens. It is read in memory only and never saved;
what leaves this module goes through `redact.py` first.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from agentcatalog.connections.secrets import SECRET_HEADER, redactor
from agentcatalog.discovery.spec_finder import registrable_domain

SKIP_METHODS = {"OPTIONS", "HEAD", "CONNECT", "TRACE"}
STATIC_PATH = re.compile(
    r"\.(js|mjs|css|map|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|eot|mp4|webm|mp3|pdf|zip|html?)$", re.IGNORECASE
)
NOT_API_CONTENT = re.compile(r"html|javascript|css|image/|font/|video/|audio/", re.IGNORECASE)


class CaptureError(ValueError):
    pass


@dataclass
class Exchange:
    """One request the web app sent, and the answer (if it was sent)."""

    method: str
    url: str
    request_headers: dict[str, str]
    request_body: Any = None  # parsed JSON or form dict; None when there is no body
    request_content_type: str = ""
    status: int = 0
    response_headers: dict[str, str] = field(default_factory=dict)
    response_body: Any = None  # parsed JSON, or None
    # False when the recorder stopped the request on purpose (a write during auto-explore):
    # we learn the action from the request without changing the user's data
    sent: bool = True

    @property
    def host(self) -> str:
        return urlsplit(self.url).hostname or ""

    @property
    def path(self) -> str:
        return urlsplit(self.url).path or "/"

    @property
    def query(self) -> list[tuple[str, str]]:
        return parse_qsl(urlsplit(self.url).query, keep_blank_values=True)


def _headers(items: list[dict[str, Any]] | None) -> dict[str, str]:
    """HAR headers -> {lower name: value}. HTTP/2 pseudo headers (`:authority`) are dropped."""
    out: dict[str, str] = {}
    for item in items or []:
        name = str(item.get("name", "")).lower()
        if name and not name.startswith(":"):
            out[name] = str(item.get("value", ""))
    return out


def _parse_body(text: str | None, content_type: str) -> Any:
    if not text:
        return None
    if "json" in content_type or text.lstrip()[:1] in ("{", "["):
        try:
            return json.loads(text)
        except ValueError:
            return None
    if "x-www-form-urlencoded" in content_type:
        return dict(parse_qsl(text, keep_blank_values=True))
    return None


def _remember_secrets(headers: dict[str, str]) -> None:
    """Cookies and auth headers in a capture are secrets too: hide them in logs from now on."""
    for name, value in headers.items():
        if name == "cookie":
            redactor.add(*(part.split("=", 1)[-1] for part in value.split(";")))
        elif SECRET_HEADER.search(name):
            redactor.add(value)


def exchange_from_entry(entry: dict[str, Any]) -> Exchange | None:
    request, response = entry.get("request") or {}, entry.get("response") or {}
    method, url = str(request.get("method", "")).upper(), str(request.get("url", ""))
    if not method or not url.startswith(("http://", "https://")):
        return None
    req_headers = _headers(request.get("headers"))
    _remember_secrets(req_headers)
    post = request.get("postData") or {}
    req_type = str(post.get("mimeType") or req_headers.get("content-type", ""))
    res_headers = _headers(response.get("headers"))
    content = response.get("content") or {}
    res_type = str(content.get("mimeType") or res_headers.get("content-type", ""))
    text = content.get("text")
    if content.get("encoding") == "base64":
        text = None  # binary answer: not API data
    return Exchange(
        method=method,
        url=url,
        request_headers=req_headers,
        request_body=_parse_body(post.get("text"), req_type),
        request_content_type=req_type.split(";")[0].strip(),
        status=int(response.get("status") or 0),
        response_headers={"content-type": res_type} if res_type else {},
        response_body=_parse_body(text, res_type),
        sent=not entry.get("_notSent", False),
    )


def is_api_call(exchange: Exchange, domain: str) -> bool:
    """The product's own API: its domain, a real method, data in or out (not a page,
    script or image), and a success (or a write the recorder held back)."""
    host = exchange.host
    if not (host == domain or host.endswith(f".{domain}")):
        return False
    if exchange.method in SKIP_METHODS or STATIC_PATH.search(exchange.path):
        return False
    if exchange.sent and not 200 <= exchange.status < 300:
        return False
    content_type = exchange.response_headers.get("content-type", "")
    if exchange.sent and content_type and NOT_API_CONTENT.search(content_type):
        return False
    has_data = exchange.response_body is not None or exchange.request_body is not None
    return has_data or exchange.method != "GET"  # a write can answer 204 with no body


def load_har(data: dict[str, Any] | str | bytes) -> list[dict[str, Any]]:
    """The entries of a HAR document."""
    if isinstance(data, str | bytes):
        try:
            data = json.loads(data)
        except ValueError as exc:
            raise CaptureError("not a HAR file: it is not valid JSON") from exc
    entries = (data.get("log") or {}).get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise CaptureError('not a HAR file: no "log.entries"')
    return entries


def api_exchanges(entries: list[dict[str, Any]], product_url: str) -> list[Exchange]:
    domain = registrable_domain(product_url)
    found = (exchange_from_entry(e) for e in entries if isinstance(e, dict))
    return [x for x in found if x is not None and is_api_call(x, domain)]
