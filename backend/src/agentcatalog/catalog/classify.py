"""Decide if an action is public, private or both.

* public  = in the documented API (OpenAPI) only;
* private = seen in the signed-in web app (captured network calls) only;
* both    = the web app calls an endpoint that is also documented.

Matching is by HTTP method + path template. Parameter names are ignored
(`/contacts/{id}` == `/contacts/{identifier}`) and the private path may have an extra
prefix, because the web app often calls the same API under another base path
(`/api/v3/contacts/{}` matches the documented `/contacts/{}`).

Web apps often use their own internal URLs for a documented action
(`contacts-api.acme.com/backend/lists` for the public `GET /contacts/lists`). Then the
path cannot match; private discovery may set `replay_hints.same_as` to the public id
(chosen by the LLM among candidates with the same method).

A match (by path or by `same_as`) is only kept when the code agrees, because an LLM guess can be wrong:
* same method and same effect (a search sent with POST is not "create");
* for reads, the two answers share at least one field name (when both are known);
* one web app endpoint for one public action, and the other way round. When several compete, the best
  wins: more shared answer fields, then more shared path words, then the LLM's own choice.
"""

from __future__ import annotations

import re
from typing import Any

from agentcatalog.catalog.model import Action

PARAM = re.compile(r"\{[^}]+\}")
FILLER = re.compile(r"^(api|apis|app|backend|internal|public|rest|service|services|v\d+|http|https|com)$")


def path_signature(path: str) -> str:
    return PARAM.sub("{}", path.rstrip("/").lower()) or "/"


def _find_public(private: Action, public_by_method: dict[str, list[tuple[str, Action]]]) -> Action | None:
    sig = path_signature(private.path)
    best: tuple[int, Action] | None = None
    for public_sig, action in public_by_method.get(private.method, []):
        exact = sig == public_sig
        with_prefix = sig.endswith(public_sig) and sig[: -len(public_sig)].startswith("/") and public_sig != "/"
        if (exact or with_prefix) and (best is None or len(public_sig) > best[0]):
            best = (len(public_sig), action)
    return best[1] if best else None


def _public_visibility(action: Action) -> str:
    return "both" if any(s.kind == "capture" for s in action.sources) else "public"


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    return word[:-1] if word.endswith("s") and not word.endswith("ss") and len(word) > 3 else word


def path_words(path: str) -> set[str]:
    """'/crm/backend/contacts/{id}/attributes' -> {'crm', 'contact', 'attribute'}"""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", PARAM.sub(" ", path)).lower()
    words = (_singular(w) for w in re.split(r"[^a-z0-9]+", text))
    return {w for w in words if len(w) > 2 and not FILLER.match(w)}


def _schema_fields(schema: Any, depth: int = 0) -> set[str]:
    if not isinstance(schema, dict) or depth > 4:
        return set()
    names = {re.sub(r"[^a-z0-9]", "", k.lower()) for k in schema.get("properties") or {}}
    for child in [*(schema.get("properties") or {}).values(), schema.get("items")]:
        names |= _schema_fields(child, depth + 1)
    for key in ("allOf", "oneOf", "anyOf"):
        for child in schema.get(key) or []:
            names |= _schema_fields(child, depth + 1)
    return {n for n in names if n}


def response_fields(action: Action) -> set[str]:
    """Field names (any depth) of the action's success answers: what data it returns."""
    names: set[str] = set()
    for status, response in action.responses.items():
        if status.startswith("2"):
            for schema in response.content.values():
                names |= _schema_fields(schema)
    return names


def compatible(captured: Action, public: Action) -> bool:
    if captured.method != public.method or captured.effect != public.effect:
        return False
    mine, theirs = response_fields(captured), response_fields(public)
    return not (captured.effect == "read" and mine and theirs and not mine & theirs)


def _score(captured: Action, public: Action) -> tuple[bool, int, float, bool]:
    """A link that was already checked (the web app half of a `both` action, given again by a new public
    discovery) wins, so a new run does not move links around."""
    before = bool(captured.replay_hints.get("linked_before")) and captured.replay_hints.get("same_as") == public.id
    shared = len(response_fields(captured) & response_fields(public))
    a, b = path_words(captured.path), path_words(public.path)
    jaccard = len(a & b) / len(a | b) if a | b else 0.0
    return before, shared, jaccard, captured.replay_hints.get("same_as") == public.id


def endpoint_of(method: str, base_url: str, path: str) -> tuple[str, str, str]:
    return method.upper(), base_url.rstrip("/"), path_signature(path)


def _current_endpoint(action: Action) -> tuple[str, str, str] | None:
    """The web app endpoint a `both` action already has (from an earlier run)."""
    found = action.replay_hints.get("private_endpoint")
    if action.visibility != "both" or not isinstance(found, dict):
        return None
    return endpoint_of(action.method, found.get("base_url", ""), found.get("path", ""))


def classify(public: list[Action], private: list[Action]) -> list[Action]:
    """Merge the two lists. Inputs are not changed; new objects are returned.

    A private action that matches a public one is folded into it: the public action
    becomes `both` and keeps the capture as an extra source and its replay hints.
    Public schemas stay as documented; the capture only proves the web app uses it.
    """
    # a public action already folded with a capture (earlier run) stays `both`
    merged = [a.model_copy(deep=True, update={"visibility": _public_visibility(a)}) for a in public]
    by_id = {a.id: a for a in merged}
    by_method: dict[str, list[tuple[str, Action]]] = {}
    for action in merged:
        by_method.setdefault(action.method, []).append((path_signature(action.path), action))

    candidates: list[tuple[tuple[bool, int, float, bool], str, str, int, Action]] = []
    for index, captured in enumerate(private):
        options = []
        same_as = by_id.get(captured.replay_hints.get("same_as") or "")
        if same_as is not None and same_as.method == captured.method:
            options.append(same_as)
        by_path = _find_public(captured, by_method)
        if by_path is not None and by_path not in options:
            options.append(by_path)
        for option in options:
            if compatible(captured, option):
                candidates.append((_score(captured, option), captured.id, option.id, index, option))

    owner: dict[str, tuple[str, str, str]] = {a.id: e for a in merged if (e := _current_endpoint(a))}
    endpoint_owner = {e: public_id for public_id, e in owner.items()}
    folded: dict[int, Action] = {}
    for _rank, _, _, index, match in sorted(candidates, key=lambda c: (*(-x for x in c[0]), c[1], c[2])):
        if index in folded:
            continue
        captured = private[index]
        endpoint = endpoint_of(captured.method, captured.base_url, captured.path)
        if owner.get(match.id, endpoint) != endpoint or endpoint_owner.get(endpoint, match.id) != match.id:
            continue  # one web app endpoint per public action, and the other way round
        owner[match.id], endpoint_owner[endpoint] = endpoint, match.id
        folded[index] = match
    for index, captured in enumerate(private):  # another capture of a linked endpoint is the same action
        public_id = endpoint_owner.get(endpoint_of(captured.method, captured.base_url, captured.path))
        if index not in folded and public_id is not None and by_id[public_id].effect == captured.effect:
            folded[index] = by_id[public_id]

    taken_ids = {a.id for a in merged}
    for index, captured in enumerate(private):
        match = folded.get(index)
        if match is not None:
            match.visibility = "both"
            match.sources += [s for s in captured.sources if s not in match.sources]
            hints = {**captured.replay_hints, **match.replay_hints}
            hints.pop("linked_before", None)  # only a marker for this merge
            # the web app's own URL, so the action can also run with a session
            match.replay_hints = {**hints, "private_endpoint": {"base_url": captured.base_url, "path": captured.path}}
            continue
        hints = {k: v for k, v in captured.replay_hints.items() if k != "linked_before"}
        action = captured.model_copy(deep=True, update={"visibility": "private", "replay_hints": hints})
        if action.id in taken_ids:  # never shadow a public action id
            action.id = f"private_{action.id}"
        taken_ids.add(action.id)
        merged.append(action)
    return merged
