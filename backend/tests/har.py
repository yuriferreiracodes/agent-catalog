"""Build HAR entries for tests. Values are fake."""

from __future__ import annotations

import json
from typing import Any

COOKIE = "sid=fake-session-cookie-123456; theme=dark"


def entry(
    method: str,
    url: str,
    status: int = 200,
    response: Any = None,
    body: Any = None,
    content_type: str = "application/json",
    headers: dict[str, str] | None = None,
    not_sent: bool = False,
) -> dict[str, Any]:
    req_headers = {"cookie": COOKIE, "x-csrf-token": "csrf-fake-987654", "accept": "application/json"}
    req_headers |= headers or {}
    item: dict[str, Any] = {
        "request": {
            "method": method,
            "url": url,
            "headers": [{"name": k, "value": v} for k, v in req_headers.items()],
        },
        "response": {
            "status": status,
            "headers": [{"name": "content-type", "value": content_type}],
            "content": {"mimeType": content_type, "text": json.dumps(response) if response is not None else ""},
        },
    }
    if body is not None:
        item["request"]["postData"] = {"mimeType": "application/json", "text": json.dumps(body)}
    if not_sent:
        item["_notSent"] = True
    return item


def acme_app() -> list[dict[str, Any]]:
    """A signed-in session in the Acme web app, with noise around the real calls."""
    contacts = {"contacts": [{"id": i, "email": f"person{i}@example.com", "name": "Jane Roe"} for i in range(6)]}
    return [
        entry("GET", "https://app.acme.test/", content_type="text/html", response=None),
        entry("GET", "https://app.acme.test/static/app.js", content_type="application/javascript"),
        entry("GET", "https://cdn.other.test/lib.js", content_type="application/javascript"),
        entry("POST", "https://www.google-analytics.test/collect", body={"v": 1}),
        entry("OPTIONS", "https://app.acme.test/api/v1/contacts"),
        entry("GET", "https://app.acme.test/api/v1/contacts?limit=10&sort=desc", response=contacts),
        entry("GET", "https://app.acme.test/api/v1/contacts?limit=50", response=contacts),
        entry("GET", "https://app.acme.test/api/v1/contacts/123/lists", response=[{"id": 1, "name": "News"}]),
        entry("GET", "https://app.acme.test/api/v1/contacts/456/lists", response=[{"id": 2, "name": "VIP"}]),
        entry("GET", "https://app.acme.test/api/v1/contacts/789", status=404, response={"error": "not found"}),
        entry("GET", "https://app.acme.test/api/v1/feature-toggles", response={"newUi": True}),
        entry("GET", "https://reports.acme.test/backend/stats/overview", response={"sent": 10, "opened": 4}),
        entry("POST", "https://app.acme.test/api/v1/contacts", body={"email": "new@example.com"}, not_sent=True),
    ]
