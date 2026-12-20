"""Check the `both` links of a saved catalog again, with the rules of `classify`.

An older run folded web app calls into public actions on the LLM's word alone: a search sent with POST
became "create segment", event categories became e-commerce categories, and seven different "account"
calls became one public action. This takes every `both` action apart again, rebuilds the web app side of
each captured endpoint from its redacted capture, and lets `classify` decide once more (same effect, a
shared answer field, one endpoint per action). Nothing is fetched and no LLM is needed: the captures hold
the calls, and an endpoint that already has its own private action keeps it (its name, schemas, replay).

Effects are computed again too, so a search sent with POST is a read (`infer_effect`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from agentcatalog.catalog.classify import classify, endpoint_of
from agentcatalog.catalog.model import Action, Parameter, Source
from agentcatalog.discovery.capture import Exchange
from agentcatalog.discovery.endpoints import Endpoint, group, infer_effect, to_action


@dataclass
class Relinked:
    actions: list[Action]
    unlinked: list[str] = field(default_factory=list)  # "public_id: web app endpoint" taken apart
    effects: list[str] = field(default_factory=list)  # "action_id: write -> read"
    rebuilt: list[str] = field(default_factory=list)  # private actions made again from a capture


def exchanges_of(capture: dict[str, Any]) -> list[Exchange]:
    """The calls of a redacted capture, as captured exchanges (values stay redacted)."""
    found = []
    # the endpoint line keeps the real host and path; a sample URL may have words hidden by the redaction
    endpoint = str(capture.get("endpoint") or "").split(" ", 1)[-1]
    for sample in capture.get("samples") or []:
        request, response = sample.get("request") or {}, sample.get("response") or {}
        url = str(request.get("url") or "")
        if endpoint:
            query = urlsplit(url).query
            url = f"{endpoint}?{query}" if query else endpoint
        headers = {str(k).lower(): str(v) for k, v in (request.get("headers") or {}).items()}
        status = str(response.get("status") or "0")
        body = response.get("body")
        found.append(
            Exchange(
                method=str(request.get("method") or "GET").upper(),
                url=url,
                request_headers=headers,
                request_body=request.get("body"),
                request_content_type=headers.get("content-type", ""),
                status=int(status) if status.isdigit() else 0,
                response_body=body if isinstance(body, dict | list) else None,
                sent=bool(sample.get("sent", True)),
            )
        )
    return [e for e in found if e.url]


def _body_fields(action: Action) -> set[str]:
    if action.request_body is None:
        return set()
    return {f for schema in action.request_body.content.values() for f in (schema.get("properties") or {})}


def _with_effect(action: Action, changes: list[str]) -> Action:
    effect = infer_effect(action.method, action.path, _body_fields(action))
    if effect == action.effect:
        return action
    changes.append(f"{action.id}: {action.effect} -> {effect}")
    return action.model_copy(update={"effect": effect})


def _web_app_side(endpoint: Endpoint, refs: list[str], public: Action, taken: set[str]) -> Action:
    base = Path(refs[0]).stem
    action_id, n = base, 2
    while action_id in taken:
        action_id, n = f"{base}_{n}", n + 1
    taken.add(action_id)
    words = action_id.replace("_", " ")
    rebuilt = to_action(
        endpoint,
        action_id,
        f"{words[:1].upper()}{words[1:]} (web app)",
        f"Web app call {endpoint.method} {endpoint.path}, seen while using the app (rebuilt from its capture).",
        public.category,
        refs[0],
        same_as=public.id,
    )
    named = {p.name for p in rebuilt.parameters if p.location == "path"}
    missing = [n for n in re.findall(r"\{([^}]+)\}", endpoint.path) if n not in named]  # values were redacted
    parameters = rebuilt.parameters + [
        Parameter(name=n, location="path", required=True, schema={"type": "string"}) for n in missing
    ]
    return rebuilt.model_copy(
        update={"sources": [Source(kind="capture", ref=r) for r in refs], "parameters": parameters}
    )


def relink(actions: Iterable[Action], captures: dict[str, dict[str, Any]]) -> Relinked:
    """`captures`: capture file name (without .json) -> redacted capture."""
    actions = list(actions)
    out = Relinked(actions=[])
    private = [_with_effect(a, out.effects) for a in actions if a.visibility == "private"]
    by_endpoint = {endpoint_of(a.method, a.base_url, a.path): a for a in private}
    taken = {a.id for a in actions}
    public: list[Action] = []
    for action in actions:
        if action.visibility == "private":
            continue
        if action.visibility == "public":
            public.append(action)
            continue
        refs = [s.ref for s in action.sources if s.kind == "capture"]
        public.append(
            action.model_copy(
                update={
                    "visibility": "public",
                    "sources": [s for s in action.sources if s.kind != "capture"],
                    "replay_hints": {k: v for k, v in action.replay_hints.items() if k not in WEB_APP_HINTS},
                }
            )
        )
        exchanges = {id(e): (e, ref) for ref in refs for e in exchanges_of(captures.get(Path(ref).stem) or {})}
        for endpoint in group([e for e, _ in exchanges.values()]):
            key = endpoint_of(endpoint.method, endpoint.base_url, endpoint.path)
            own = sorted({ref for e, ref in exchanges.values() if any(e is s for s in endpoint.samples)})
            out.unlinked.append(f"{action.id}: {endpoint.key}")
            known = by_endpoint.get(key)
            if known is not None:  # the endpoint has its own private action: keep it, and link it again
                hints = {**known.replay_hints, "same_as": known.replay_hints.get("same_as") or action.id}
                sources = known.sources + [Source(kind="capture", ref=r) for r in own if r not in known.sources]
                index = private.index(known)
                private[index] = known.model_copy(update={"replay_hints": hints, "sources": _unique(sources)})
                by_endpoint[key] = private[index]
                continue
            rebuilt = _with_effect(_web_app_side(endpoint, own, action, taken), [])
            private.append(rebuilt)
            by_endpoint[key] = rebuilt
            out.rebuilt.append(rebuilt.id)
    out.actions = classify(public, private)
    return out


def _unique(sources: list[Source]) -> list[Source]:
    seen: list[Source] = []
    for source in sources:
        if source not in seen:
            seen.append(source)
    return seen


# hints that describe the web app side of a `both` action; they go when the link is taken apart
WEB_APP_HINTS = {"private_endpoint", "same_as", "calls_seen", "sent_during_capture", "headers_seen"}
