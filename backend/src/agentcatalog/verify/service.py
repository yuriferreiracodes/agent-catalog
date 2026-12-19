"""Run a verification and keep its results.

Used by the CLI (`agentcatalog verify`), the API (`POST .../verifications`) and at the
end of every discovery run, so each catalog version gets a coverage number.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.catalog.model import Action
from agentcatalog.catalog.store import now_iso
from agentcatalog.verify.openapi_diff import fetch_official, verify
from agentcatalog.verify.report import to_dict

VERIFICATIONS = "verifications"
FetchFn = Callable[[list[str]], list[tuple[str, dict[str, Any]]]]


class NoSpecSources(ValueError):
    pass


def verify_actions(actions: list[Action], spec_urls: list[str], fetch: FetchFn = fetch_official) -> dict[str, Any]:
    """Blocking (network). Returns the report as a dict (see report.to_dict)."""
    if not spec_urls:
        raise NoSpecSources("the catalog has no spec sources to compare with")
    official = fetch(spec_urls)
    report = verify(actions, official)
    return to_dict(report, actions, [url for url, _ in official])


class VerificationRepository:
    def __init__(self, db: AsyncDatabase):
        self.items = db[VERIFICATIONS]

    async def ensure_indexes(self) -> None:
        await self.items.create_index([("product", 1), ("created_at", DESCENDING)])

    async def save(
        self, product: str, version: int, data: dict[str, Any], created_at: str | None = None
    ) -> dict[str, Any]:
        """`created_at` is now, unless the report was made earlier (a committed report loaded on first start)."""
        doc = {"product": product, "version": version, "created_at": created_at or now_iso(), **data}
        await self.items.insert_one(doc)
        doc.pop("_id", None)
        return doc

    async def latest(self, product: str, version: int | None = None) -> dict[str, Any] | None:
        query: dict[str, Any] = {"product": product}
        if version is not None:
            query["version"] = version
        return await self.items.find_one(query, {"_id": 0}, sort=[("created_at", DESCENDING)])
