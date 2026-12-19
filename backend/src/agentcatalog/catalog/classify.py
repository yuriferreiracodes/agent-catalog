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
(chosen by the LLM among candidates with the same method), and that wins.
"""

from __future__ import annotations

import re

from agentcatalog.catalog.model import Action

PARAM = re.compile(r"\{[^}]+\}")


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

    taken_ids = {a.id for a in merged}
    for captured in private:
        same_as = captured.replay_hints.get("same_as")
        match = by_id.get(same_as) if same_as else None
        if match is None or match.method != captured.method:
            match = _find_public(captured, by_method)
        if match is not None:
            match.visibility = "both"
            match.sources += [s for s in captured.sources if s not in match.sources]
            match.replay_hints = {
                **captured.replay_hints,
                **match.replay_hints,
                # the web app's own URL, so the action can also run with a session
                "private_endpoint": {"base_url": captured.base_url, "path": captured.path},
            }
            continue
        action = captured.model_copy(deep=True, update={"visibility": "private"})
        if action.id in taken_ids:  # never shadow a public action id
            action.id = f"private_{action.id}"
        taken_ids.add(action.id)
        merged.append(action)
    return merged
