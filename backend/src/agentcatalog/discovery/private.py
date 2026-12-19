"""Private discovery: captured network calls -> private actions + redacted evidence.

    HAR entries (from the recorder or a DevTools export)
      -> the product's own API calls (capture.py)
      -> endpoints: method + host + path template (endpoints.py)
      -> names, descriptions, business or noise, same as a public action? (describe.py)
      -> actions with inferred schemas + one redacted capture per action (redact.py)

Merging with the public catalog (public / private / both) is done by `classify`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agentcatalog.catalog.model import Action
from agentcatalog.discovery.capture import api_exchanges
from agentcatalog.discovery.describe import DescribeFn, default_describe
from agentcatalog.discovery.endpoints import group, to_action, unique_ids
from agentcatalog.discovery.redact import capture_record, personal_values
from agentcatalog.discovery.spec_finder import Emit, noop


@dataclass
class PrivateResult:
    actions: list[Action] = field(default_factory=list)
    captures: dict[str, dict[str, Any]] = field(default_factory=dict)  # action id -> redacted capture
    calls_total: int = 0
    calls_kept: int = 0
    endpoints: int = 0
    noise: list[str] = field(default_factory=list)  # endpoints judged not to be business actions
    named_by: str = ""


def evidence_ref(product: str, action_id: str) -> str:
    return f"evidence/{product}/captures/{action_id}.json"


def discover_private(
    entries: list[dict[str, Any]],
    product: str,
    product_url: str,
    public: list[Action],
    captured_at: str,
    origin: str,
    describe: DescribeFn = default_describe,
    emit: Emit = noop,
) -> PrivateResult:
    result = PrivateResult(calls_total=len(entries))
    exchanges = api_exchanges(entries, product_url)
    result.calls_kept = len(exchanges)
    emit("filter", f"{len(exchanges)} of {len(entries)} calls are the product's own API calls")

    endpoints = group(exchanges)
    result.endpoints = len(endpoints)
    emit("group", f"{len(endpoints)} endpoints (method + path template)")
    if not endpoints:
        return result

    descriptions, result.named_by = describe(endpoints, public)
    emit("describe", f"named and classified by {result.named_by}")

    kept = [(e, d) for e, d in zip(endpoints, descriptions, strict=True) if d.business]
    result.noise = [e.key for e, d in zip(endpoints, descriptions, strict=True) if not d.business]
    if result.noise:
        emit("noise", f"{len(result.noise)} endpoints are not business actions (tracking, UI...)")

    personal = personal_values(exchanges)  # hidden in every capture, wherever they appear
    ids = unique_ids([d.id for _, d in kept], [e for e, _ in kept])
    for (endpoint, desc), action_id in zip(kept, ids, strict=True):
        ref = evidence_ref(product, action_id)
        result.actions.append(
            to_action(endpoint, action_id, desc.name, desc.description, desc.category, ref, desc.same_as, personal)
        )
        result.captures[action_id] = capture_record(endpoint, action_id, origin, captured_at, personal)
    same = sum(1 for a in result.actions if a.replay_hints.get("same_as"))
    emit("actions", f"{len(result.actions)} business actions ({same} look like a public action)")
    return result
