"""Discovery runs: one document per run in MongoDB, with its status and progress events.

The web app starts a run and then reads it to show progress (the live stream comes
with the web interface). Events are capped so a noisy run cannot grow without limit.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.catalog.store import now_iso

RUNS = "discovery_runs"
MAX_EVENTS = 500
Status = Literal["queued", "running", "succeeded", "failed"]


class RunEvent(BaseModel):
    at: str
    stage: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class RunResult(BaseModel):
    product: str
    version: int
    new_version: bool
    counts: dict[str, int]
    skipped_operations: int = 0
    # private discovery
    private_found: int | None = None
    same_as_public: int | None = None
    noise_skipped: int | None = None
    named_by: str | None = None
    # filled when the new version was checked against the official spec
    verification_ok: bool | None = None
    coverage_percent: float | None = None


class DiscoveryRun(BaseModel):
    id: str
    kind: Literal["public", "private"] = "public"
    origin: str | None = None  # private runs: explore | har
    product_url: str
    spec_urls: list[str] = Field(default_factory=list)
    status: Status = "queued"
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    events: list[RunEvent] = Field(default_factory=list)
    result: RunResult | None = None
    error: str | None = None


class RunNotFound(LookupError):
    pass


class DiscoveryRunRepository:
    def __init__(self, db: AsyncDatabase):
        self.runs = db[RUNS]

    async def ensure_indexes(self) -> None:
        await self.runs.create_index([("created_at", DESCENDING)])

    async def create(
        self, product_url: str, spec_urls: list[str], kind: str = "public", origin: str | None = None
    ) -> DiscoveryRun:
        run = DiscoveryRun(
            id=uuid.uuid4().hex,
            kind=kind,
            origin=origin,
            product_url=product_url,
            spec_urls=spec_urls,
            created_at=now_iso(),
        )
        await self.runs.insert_one({"_id": run.id, **run.model_dump(exclude={"id"})})
        return run

    async def get(self, run_id: str) -> DiscoveryRun:
        doc = await self.runs.find_one({"_id": run_id})
        if doc is None:
            raise RunNotFound(run_id)
        return DiscoveryRun.model_validate({"id": doc.pop("_id"), **doc})

    async def recent(self, limit: int = 20) -> list[DiscoveryRun]:
        cursor = self.runs.find({}, {"events": 0}).sort("created_at", DESCENDING).limit(limit)
        return [DiscoveryRun.model_validate({"id": doc.pop("_id"), **doc}) async for doc in cursor]

    async def add_event(self, run_id: str, stage: str, message: str, data: dict[str, Any] | None = None) -> None:
        event = RunEvent(at=now_iso(), stage=stage, message=message, data=data or {})
        await self.runs.update_one(
            {"_id": run_id}, {"$push": {"events": {"$each": [event.model_dump()], "$slice": -MAX_EVENTS}}}
        )

    async def _set(self, run_id: str, fields: dict[str, Any]) -> DiscoveryRun:
        doc = await self.runs.find_one_and_update(
            {"_id": run_id}, {"$set": fields}, return_document=ReturnDocument.AFTER
        )
        if doc is None:
            raise RunNotFound(run_id)
        return DiscoveryRun.model_validate({"id": doc.pop("_id"), **doc})

    async def mark_running(self, run_id: str) -> DiscoveryRun:
        return await self._set(run_id, {"status": "running", "started_at": now_iso()})

    async def succeed(self, run_id: str, result: RunResult) -> DiscoveryRun:
        return await self._set(run_id, {"status": "succeeded", "finished_at": now_iso(), "result": result.model_dump()})

    async def fail(self, run_id: str, error: str) -> DiscoveryRun:
        return await self._set(run_id, {"status": "failed", "finished_at": now_iso(), "error": error})
