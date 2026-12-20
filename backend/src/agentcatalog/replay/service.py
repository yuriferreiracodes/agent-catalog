"""Run an action for a user, check the result, keep the evidence.

A replay record is what we can show later: which action ran, how (public API or web
app session), what the product answered, and how the result was checked. It is redacted
like a capture (`redact.py`): no credentials, no personal values. Records live in MongoDB
(`replays`); `agentcatalog export` writes them to `evidence/<product>/replays/`.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.catalog.invocation import Credentials
from agentcatalog.catalog.model import Action, Replay, ReplayStatus
from agentcatalog.catalog.repository import CatalogRepository, NotFound
from agentcatalog.connections.secrets import redactor
from agentcatalog.discovery.capture import Exchange
from agentcatalog.discovery.redact import personal_values, redact_exchange, redact_value
from agentcatalog.replay.checks import Check, Verification, run_check, suggest_check
from agentcatalog.replay.executor import Executor, Result, Route

REPLAYS = "replays"


class RunRequest(BaseModel):
    inputs: dict[str, Any] = Field(default_factory=dict)
    route: Route | None = None
    confirm: bool = False  # required for actions that change data
    check: Check | None = None  # how to verify; default: found from the catalog
    auto_check: bool = True


class AgentRequest(RunRequest):
    """A run asked by a chat agent. Only the server builds it (the chat service), never a client: the API takes
    a `RunRequest`, so nobody can mark a run of their own as a fresh agent's."""

    chat: str  # the chat that ran it: a fresh agent, which started with the catalog only


class CheckRecord(BaseModel):
    action_id: str
    reason: str
    expected_status: int | None = None
    expected_values: int = 0  # how many sent values had to show up, or be gone (values are not kept)
    passed: bool
    message: str
    problems: list[str] = Field(default_factory=list)
    attempts: int = 0


class ReplayRecord(BaseModel):
    id: str
    product: str
    catalog_version: int
    action_id: str
    action_name: str
    visibility: str
    effect: str
    route: Route
    endpoint: str
    by_fresh_agent: bool
    chat: str | None = None  # the chat of the fresh agent that ran it (short id), for by_fresh_agent runs
    started_at: str
    duration_ms: int
    outcome: str
    message: str
    sent: bool
    status: ReplayStatus  # passed: sent, answered OK and (for writes) checked in the product
    schema_problems: list[str] = Field(default_factory=list)
    verification: CheckRecord | None = None
    redacted: Literal[True] = True
    inputs: Any = None  # redacted
    samples: list[dict[str, Any]] = Field(default_factory=list)  # the action call, then the check call

    @property
    def evidence_path(self) -> str:
        return f"evidence/{self.product}/replays/{self.id}.json"


def _exchange(result: Result) -> Exchange | None:
    call = result.call
    if call is None or call.status is None:
        return None
    request = call.request
    query = "&".join(
        f"{k}={v}" for k, values in request.params.items() for v in (values if isinstance(values, list) else [values])
    )
    return Exchange(
        method=request.method,
        url=request.url + (f"?{query}" if query else ""),
        request_headers={k.lower(): v for k, v in request.headers.items()},
        request_body=request.json if request.json is not None else request.data,
        status=call.status,
        response_headers={"content-type": call.content_type},
        response_body=call.body,
    )


def _status(action: Action, result: Result, verification: Verification | None) -> ReplayStatus:
    if not result.sent:
        return "not_run"
    if not result.ok:
        return "failed"
    if verification is not None:
        return "passed" if verification.passed else "failed"
    return "passed" if action.effect == "read" else "unverified"


def build_record(
    product: str,
    catalog_version: int,
    action: Action,
    request: RunRequest,
    result: Result,
    verification: Verification | None,
    started_at: datetime,
    duration_ms: int,
) -> ReplayRecord:
    exchanges = [
        e for e in (_exchange(result), verification and verification.result and _exchange(verification.result)) if e
    ]
    personal = personal_values(exchanges)
    samples = [
        {"role": role, **redact_exchange(e, personal)} for role, e in zip(("action", "check"), exchanges, strict=False)
    ]
    check = verification.check if verification else None
    record = ReplayRecord(
        # dots keep the name from looking like one long token to the evidence scan
        id=f"{started_at.strftime('%Y%m%d-%H%M%S')}.{uuid.uuid4().hex[:6]}.{action.id}",
        product=product,
        catalog_version=catalog_version,
        action_id=action.id,
        action_name=action.name,
        visibility=action.visibility,
        effect=action.effect,
        route=result.route,
        endpoint=f"{result.call.request.method} {result.call.request.url.split('?')[0]}" if result.call else "",
        by_fresh_agent=isinstance(request, AgentRequest),
        chat=request.chat[:12] if isinstance(request, AgentRequest) else None,  # a full id looks like a token
        started_at=started_at.isoformat(timespec="seconds"),
        duration_ms=duration_ms,
        outcome=result.outcome,
        message=result.message,
        sent=result.sent,
        status=_status(action, result, verification),
        schema_problems=result.schema_problems,
        verification=CheckRecord(
            action_id=check.action_id if check else "",
            reason=check.reason if check else "",
            expected_status=check.status if check else None,
            expected_values=len(check.contains) + len(check.absent) + len(check.fields) if check else 0,
            passed=verification.passed,
            message=verification.message,
            problems=verification.problems,
            attempts=verification.attempts,
        )
        if verification
        else None,
        inputs=redact_value(request.inputs),
        samples=samples,
    )
    # last step, like captures: no known secret and no personal value survives anywhere
    text = redactor.redact(record.model_dump_json())
    for value in sorted(personal, key=len, reverse=True):
        text = text.replace(json.dumps(value)[1:-1], "***")
    return ReplayRecord.model_validate_json(text)


def execute(
    product: str,
    catalog_version: int,
    action: Action,
    actions: list[Action],
    executor: Executor,
    request: RunRequest,
    sleep: Callable[[float], None] = time.sleep,
) -> ReplayRecord:
    return execute_full(product, catalog_version, action, actions, executor, request, sleep)[0]


def execute_full(
    product: str,
    catalog_version: int,
    action: Action,
    actions: list[Action],
    executor: Executor,
    request: RunRequest,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[ReplayRecord, Result]:
    """Run the action, then check it in the product (blocking: call it in a thread).
    Returns the redacted record (evidence) and the raw result (for the agent, memory only)."""
    started_at = datetime.now(UTC)
    clock = time.monotonic()
    result = executor.run(action, request.inputs, request.route, confirmed=request.confirm)
    verification: Verification | None = None
    if result.ok and action.effect != "read":
        check = request.check or (
            suggest_check(action, request.inputs, result, actions) if request.auto_check else None
        )
        if check is not None:
            verification = run_check(check, actions, executor, sleep)
    elif result.ok and request.check is not None:  # a read with an explicit expectation
        verification = run_check(request.check, actions, executor, sleep)
    duration_ms = int((time.monotonic() - clock) * 1000)
    record = build_record(product, catalog_version, action, request, result, verification, started_at, duration_ms)
    return record, result


class ReplayRepository:
    def __init__(self, db: AsyncDatabase):
        self.items = db[REPLAYS]

    async def ensure_indexes(self) -> None:
        await self.items.create_index("id", unique=True)
        await self.items.create_index([("product", 1), ("action_id", 1), ("started_at", DESCENDING)])

    async def save(self, record: ReplayRecord) -> None:
        await self.items.replace_one({"id": record.id}, record.model_dump(), upsert=True)

    async def get(self, replay_id: str) -> ReplayRecord | None:
        doc = await self.items.find_one({"id": replay_id}, {"_id": 0})
        return ReplayRecord.model_validate(doc) if doc else None

    async def list(
        self, product: str, action_id: str | None = None, limit: int = 50, offset: int = 0
    ) -> list[ReplayRecord]:
        query: dict[str, Any] = {"product": product}
        if action_id:
            query["action_id"] = action_id
        cursor = self.items.find(query, {"_id": 0}).sort([("started_at", DESCENDING), ("id", DESCENDING)])
        cursor = cursor.skip(offset).limit(limit)
        return [ReplayRecord.model_validate(doc) async for doc in cursor]


class ReplayService:
    """Glue for the API and the CLI: catalog + credentials + executor + records."""

    def __init__(
        self,
        catalog: CatalogRepository,
        replays: ReplayRepository,
        credentials: Callable[[str], Credentials],
        client_factory: Callable[[], httpx.Client],
    ):
        self.catalog = catalog
        self.replays = replays
        self.credentials = credentials
        self.client_factory = client_factory

    async def run(self, product: str, action_id: str, request: RunRequest) -> ReplayRecord:
        return (await self.run_full(product, action_id, request))[0]

    async def run_full(self, product: str, action_id: str, request: RunRequest) -> tuple[ReplayRecord, Result]:
        version, actions = await self.catalog.load_all(product)
        action = next((a for a in actions if a.id == action_id), None)
        if action is None:
            raise NotFound(f"no action {action_id} in {product} version {version.version}")
        credentials = await asyncio.to_thread(self.credentials, product)
        executor = Executor(version.meta.product_url, version.meta.auth_methods, credentials, self.client_factory)
        record, result = await asyncio.to_thread(
            execute_full, product, version.version, action, actions, executor, request
        )
        if record.sent:
            await self.replays.save(record)
            if not replaces_summary(action.replay, record.status, record.by_fresh_agent):
                return record, result
            replay = Replay(
                status=record.status,
                by_fresh_agent=record.by_fresh_agent,
                evidence=record.evidence_path,
                verified_at=record.started_at,
                note=(record.verification.message if record.verification else record.message)[:300],
            )
            await self.catalog.set_replay(product, version.version, action_id, replay)
        return record, result


def replaces_summary(current: Replay, status: str, by_fresh_agent: bool) -> bool:
    """A new run becomes the action's replay, except a passing run by the owner (the UI's Run
    button, a check by hand) over a fresh agent's pass: it adds nothing, and the catalog would lose
    the proof that an agent with only the catalog could do it. A failing run always replaces it."""
    return not (current.status == "passed" and current.by_fresh_agent and status == "passed" and not by_fresh_agent)


LINK = re.compile(r"replays/([\w.-]+?)\.json")


def linked_replays(product_evidence: Path, actions: list[Action]) -> set[str]:
    """Replay ids that a committed file points to: each action's last run, the e2e report and the
    batch reports. Only these are evidence; MongoDB keeps every run."""
    texts = [a.replay.evidence or "" for a in actions]
    texts += [p.read_text() for p in product_evidence.rglob("*") if p.is_file() and p.parent.name != "replays"]
    return {replay_id for text in texts for replay_id in LINK.findall(text)}


def write_replays(directory: Path, records: list[ReplayRecord], keep: set[str] | None = None) -> int:
    """One file per replay. With `keep`, only those are written and any other file is removed, so the
    folder holds what something links to, not every run (a file still linked is never removed)."""
    directory.mkdir(parents=True, exist_ok=True)
    records = [r for r in records if keep is None or r.id in keep]
    for record in records:
        (directory / f"{record.id}.json").write_text(record.model_dump_json(indent=2) + "\n")
    if keep is not None:
        for old in directory.glob("*.json"):
            if old.stem not in keep:
                old.unlink()
    return len(records)
