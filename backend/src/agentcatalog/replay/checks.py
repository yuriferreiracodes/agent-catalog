"""Check the real result in the product: after an action, a read action must show it.

A 2xx answer only says the product accepted the request. To prove the change happened,
we read it back with another catalog action:

- create  `POST /things`           -> `GET /things/{id}` shows the values we sent
- update  `PUT|PATCH /things/{id}` -> `GET /things/{id}` shows the values we sent, each under its own key
  (so a flag like `{"enabled": false}` is compared too: a bare `false` could match anything)
- delete  `DELETE /things/{id}`    -> `GET /things/{id}` answers 404
- add     `POST /groups/{id}/members/add`    -> `GET /groups/{id}/members` shows the values we sent
- remove  `POST /groups/{id}/members/remove` -> `GET /groups/{id}/members` no longer shows them

The pairs are found from the REST shape of the paths, so this works in any product.
When there is no such read action, the caller (the agent) can give its own `Check`.
A check only runs read actions: verifying never changes data.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field

from agentcatalog.catalog.model import Action
from agentcatalog.replay.executor import Executor, Result, Route

ID_KEYS = ("id", "uuid", "key", "identifier")
MIN_CONTAINS = 3
MAX_CONTAINS = 5
ADD_VERBS = {"add", "attach", "assign", "subscribe", "link", "include"}
REMOVE_VERBS = {"remove", "detach", "unassign", "unsubscribe", "unlink", "exclude"}
DELETE_WORDS = {"delete", "remove", "destroy", "trash", "erase"}
ID_LIST_KEY = re.compile(r"^(ids|.*_ids|.*Ids)$")
ATTEMPTS = 3  # some products show a change a moment later
WAIT_SECONDS = 1.0


class Check(BaseModel):
    """Read `action_id` with `inputs`; the answer must have `status` (default: any 2xx),
    every value in `contains` somewhere in its body (case-insensitive), and every `fields`
    key somewhere in its body with that exact value (booleans included)."""

    action_id: str
    inputs: dict[str, Any] = Field(default_factory=dict)
    route: Route | None = None
    status: int | None = None
    contains: list[Any] = Field(default_factory=list)
    absent: list[Any] = Field(default_factory=list)  # values that must NOT be in the answer (after a remove)
    fields: dict[str, Any] = Field(default_factory=dict)  # key -> exact value that must be in the answer (updates)
    reason: str = ""


@dataclass
class Verification:
    check: Check | None
    passed: bool
    message: str
    result: Result | None = None
    problems: list[str] = field(default_factory=list)
    attempts: int = 0


def _shape(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{}", path.rstrip("/"))


def _path_inputs(values: dict[str, Any]) -> dict[str, Any]:
    """Inputs for the read-back: a read with no path values (a settings page: PATCH /settings -> GET /settings)
    gets no `path` block at all, because its input schema does not allow one."""
    return {"path": values} if values else {}


def _path_params(path: str) -> list[str]:
    return re.findall(r"\{([^}]+)\}", path)


def _new_id(body: Any) -> Any:
    """The id of a created thing: `{"id": 7}`, `{"data": {"id": 7}}`..."""
    if isinstance(body, dict):
        for key in ID_KEYS:
            if isinstance(body.get(key), str | int) and not isinstance(body.get(key), bool):
                return body[key]
        for value in body.values():
            if isinstance(value, dict) and (found := _new_id(value)) is not None:
                return found
    return None


def _sent_values(inputs: dict[str, Any]) -> list[Any]:
    """Simple values we sent in the body: they must show up when we read the thing back."""
    body = inputs.get("body")
    if not isinstance(body, dict):
        return []
    values = [
        v
        for v in body.values()
        if (isinstance(v, str) and len(v) >= MIN_CONTAINS) or (isinstance(v, int | float) and not isinstance(v, bool))
    ]
    return values[:MAX_CONTAINS]


def _sent_fields(inputs: dict[str, Any]) -> dict[str, Any]:
    """Top-level body fields with a plain value, booleans included, for an update's read-back.
    `_sent_values` skips booleans because a bare `true` is in almost any answer; under its own
    key it proves the change (`PATCH {"utmTrackingEnabled": false}` -> the read shows `false`)."""
    body = inputs.get("body")
    if not isinstance(body, dict):
        return {}
    plain = [(k, v) for k, v in body.items() if isinstance(v, str | int | float | bool)]
    return dict(plain[:MAX_CONTAINS])


def _sent_members(inputs: dict[str, Any]) -> list[Any]:
    """Values in the body's lists (`{"emails": ["a@b.co"]}`, `{"ids": [5]}`): what an add or remove is about."""
    body = inputs.get("body")
    if not isinstance(body, dict):
        return []
    found = [
        v
        for value in body.values()
        if isinstance(value, list)
        for v in value
        if (isinstance(v, str) and len(v) >= MIN_CONTAINS) or (isinstance(v, int | float) and not isinstance(v, bool))
    ]
    return found[:MAX_CONTAINS]


def _membership_check(
    action: Action, inputs: dict[str, Any], result: Result, actions: list[Action], path_values: list[Any]
) -> Check | None:
    """`POST .../members/add|remove`: read the collection without the verb."""
    parts = action.path.rstrip("/").split("/")
    verb = parts[-1].lower()
    if verb not in ADD_VERBS | REMOVE_VERBS or None in path_values:
        return None
    target = _read_back(action, actions, _shape("/".join(parts[:-1])))
    members = _sent_members(inputs)
    if target is None or not members:
        return None
    added = verb in ADD_VERBS
    return Check(
        action_id=target.id,
        inputs=_path_inputs(_rename(target, path_values, _path_params(target.path))),
        route=result.route,
        contains=members if added else [],
        absent=[] if added else members,
        # no values in the reason: it goes to the evidence, and the values may be emails
        reason=f"{target.id} {'shows' if added else 'no longer shows'} the {len(members)} sent value(s)",
    )


def _read_back(action: Action, actions: list[Action], shape: str) -> Action | None:
    for candidate in actions:
        if (
            candidate.method == "GET"
            and candidate.effect == "read"
            and candidate.base_url == action.base_url
            and _shape(candidate.path) == shape
            and len(_path_params(candidate.path)) == shape.count("{}")
        ):
            return candidate
    return None


LISTING_WORDS = ("visible", "listing", "list", "all")


def _listing_read(action: Action, actions: list[Action]) -> Action | None:
    """A list of the action's items when there is no read of one item: `POST /view` and
    `DELETE /view/{id}/order/{o}/remove` -> `GET /view/listing/visible`, on the same host, under the
    same first path word. A list of what is shown ("visible") first: a removed item may stay hidden."""
    first = action.path.strip("/").split("/")[0]
    found = [
        c
        for c in actions
        if c.method == "GET"
        and c.effect == "read"
        and c.base_url == action.base_url
        and not _path_params(c.path)
        and c.path.strip("/").split("/")[0] == first
        and c.path.rstrip("/") != action.path.rstrip("/")
        and any(w in c.path.lower() for w in LISTING_WORDS)
    ]
    rank = {w: i for i, w in enumerate(LISTING_WORDS)}
    found.sort(key=lambda c: (min(rank[w] for w in LISTING_WORDS if w in c.path.lower()), c.path, c.id))
    return found[0] if found else None


def _listing_inputs(listing: Action, inputs: dict[str, Any]) -> dict[str, Any]:
    """Required query values of the list read: the value sent under the same name (`object_type`
    for `objectType`), else the example from the capture. Never a guess."""

    def norm(name: str) -> str:
        return re.sub(r"[^a-z0-9]", "", name.lower())

    sent = {
        norm(k): v
        for block in ("body", "query")
        if isinstance(inputs.get(block), dict)
        for k, v in inputs[block].items()
        if isinstance(v, str | int)
    }
    query: dict[str, Any] = {}
    for param in listing.parameters:
        if param.location != "query" or not param.required:
            continue
        examples = param.schema_.get("examples") or ([param.schema_["example"]] if "example" in param.schema_ else [])
        value = sent.get(norm(param.name), examples[0] if examples else None)
        if value is not None:
            query[param.name] = value
    return {"query": query} if query else {}


def _item_read(action: Action, actions: list[Action]) -> Action | None:
    """The read of one item of the action's category (`GET .../contacts/{id}` for `contacts`),
    on the action's own host first: a bulk route has no read of its own path."""
    category = action.category.lower()
    found = [
        c
        for c in actions
        if c.method == "GET"
        and c.effect == "read"
        and len(_path_params(c.path)) == 1
        and c.path.rstrip("/").endswith("}")
        and c.path.rstrip("/").split("/")[-2].lower() == category
    ]
    found.sort(key=lambda c: (c.base_url != action.base_url, c.id))
    return found[0] if found else None


def _bulk_delete_check(action: Action, inputs: dict[str, Any], actions: list[Action]) -> Check | None:
    """`POST /actions {"action": "CONTACT_DELETE", "ids": [15]}`: a route that names what it does
    in a body value and the items in an id list. After a delete, the first item must read 404."""
    body = inputs.get("body")
    if not isinstance(body, dict):
        return None
    words = {w for v in body.values() if isinstance(v, str) for w in re.split(r"[^a-z]+", v.lower()) if w}
    ids = next((v for k, v in body.items() if ID_LIST_KEY.match(k) and isinstance(v, list) and v), None)
    target = _item_read(action, actions) if ids and words & DELETE_WORDS else None
    if target is None or ids is None:
        return None
    name = _path_params(target.path)[0]
    return Check(
        action_id=target.id,
        inputs=_path_inputs(_rename(target, [ids[0]], [name])),
        status=404,
        reason=f"the item is gone (the first of {len(ids)} sent)" if len(ids) > 1 else "the item is gone",
    )


def _typed(action: Action, name: str, value: Any) -> Any:
    """A path value in the type the read action declares: `listId` is an integer in one
    product, `{id}` a string in another. A wrong type fails our own input check."""
    kind = next((p.schema_.get("type") for p in action.parameters if p.location == "path" and p.name == name), None)
    text = str(value)
    if kind == "integer" and re.fullmatch(r"-?\d+", text):
        return int(text)
    if kind == "number" and re.fullmatch(r"-?\d+(\.\d+)?", text):
        return float(text)
    return text  # a string, or no type: path values are text in a URL


def _rename(target: Action, values: list[Any], names: list[str]) -> dict[str, Any]:
    return {name: _typed(target, name, value) for name, value in zip(names, values, strict=False)}


def suggest_check(action: Action, inputs: dict[str, Any], result: Result, actions: list[Action]) -> Check | None:
    """The read-back check for a write, or None when the catalog has no fitting read action."""
    if action.effect == "read" or not result.ok or result.call is None:
        return None
    shape = _shape(action.path)
    path_values = [inputs.get("path", {}).get(n) for n in _path_params(action.path)]
    if action.method == "POST" and (membership := _membership_check(action, inputs, result, actions, path_values)):
        return membership
    if action.method == "POST" and (bulk := _bulk_delete_check(action, inputs, actions)):
        return bulk
    if action.method == "POST":
        new_id = _new_id(result.call.body)
        target = _read_back(action, actions, shape + "/{}")
        if new_id is not None and target is None and (listing := _listing_read(action, actions)):
            return Check(
                action_id=listing.id,
                inputs=_listing_inputs(listing, inputs),
                route=result.route,
                contains=[new_id],
                reason=f"the new item ({new_id}) is in the list {listing.id}",
            )
        if target is None or new_id is None:
            return None
        names = _path_params(target.path)
        values = [*path_values, new_id]
        return Check(
            action_id=target.id,
            inputs=_path_inputs(_rename(target, values, names)),
            route=result.route,
            contains=_sent_values(inputs),
            reason=f"the new item ({new_id}) can be read back with {target.id}",
        )
    target = _read_back(action, actions, shape)
    words = set(re.split(r"[^a-z]+", action.path.lower()))
    if target is None and action.method == "DELETE" and path_values and None not in path_values:
        # removed from a list, not deleted (`.../remove`): the list no longer shows it
        listing = _listing_read(action, actions) if words & DELETE_WORDS else None
        if listing is not None:
            return Check(
                action_id=listing.id,
                inputs=_listing_inputs(listing, inputs),
                route=result.route,
                absent=[path_values[0]],
                reason=f"the item is no longer in the list {listing.id}",
            )
    if target is None or None in path_values:
        return None
    check_inputs = _path_inputs(_rename(target, path_values, _path_params(target.path)))
    if action.method == "DELETE":
        return Check(
            action_id=target.id, inputs=check_inputs, route=result.route, status=404, reason="the item is gone"
        )
    sent = _sent_fields(inputs)
    return Check(
        action_id=target.id,
        inputs=check_inputs,
        route=result.route,
        fields=sent,
        reason=f"the item shows the {len(sent)} new value(s)" if sent else "the item can still be read",
    )


def _contains(body: Any, wanted: Any) -> bool:
    if isinstance(body, dict):
        return any(_contains(v, wanted) for v in body.values())
    if isinstance(body, list):
        return any(_contains(v, wanted) for v in body)
    if isinstance(wanted, str) and isinstance(body, str):
        return body.casefold() == wanted.casefold()
    return body == wanted and not isinstance(body, bool)


def _field_values(body: Any, key: str) -> list[Any]:
    """Every value stored under `key`, at any depth (`{"data": {"enabled": false}}`)."""
    if isinstance(body, dict):
        here = [body[key]] if key in body else []
        return here + [v for value in body.values() for v in _field_values(value, key)]
    if isinstance(body, list):
        return [v for item in body for v in _field_values(item, key)]
    return []


def _same(found: Any, wanted: Any) -> bool:
    """Equal and of the same kind: `False` is not `0`, text is compared without case."""
    if isinstance(found, bool) or isinstance(wanted, bool):
        return isinstance(found, bool) and isinstance(wanted, bool) and found is wanted
    if isinstance(found, str) and isinstance(wanted, str):
        return found.casefold() == wanted.casefold()
    return found == wanted


def _field_problems(body: Any, fields: dict[str, Any]) -> list[str]:
    problems = []
    for key, wanted in fields.items():
        found = _field_values(body, key)
        if not found:
            problems.append(f"field {key!r} not found in the answer")
        elif not any(_same(v, wanted) for v in found):
            # the values may be personal (a name): show only their kind
            problems.append(f"field {key!r} does not have the sent value ({type(wanted).__name__})")
    return problems


def _judge(check: Check, result: Result) -> list[str]:
    call = result.call
    if call is None or call.status is None:
        return [result.message]
    if check.status is not None:
        return [] if call.status == check.status else [f"expected HTTP {check.status}, got {call.status}"]
    if not result.ok:
        return [result.message]
    missing = [f"value {v!r} not found in the answer" for v in check.contains if not _contains(call.body, v)]
    missing += _field_problems(call.body, check.fields)
    return missing + [f"value {v!r} is still in the answer" for v in check.absent if _contains(call.body, v)]


def run_check(
    check: Check,
    actions: list[Action],
    executor: Executor,
    sleep: Callable[[float], None],
    attempts: int = ATTEMPTS,
) -> Verification:
    by_id = {a.id: a for a in actions}
    action = by_id.get(check.action_id)
    if action is None:
        return Verification(check, False, f"unknown check action {check.action_id}")
    if action.effect != "read":
        return Verification(check, False, f"{check.action_id} changes data: a check may only read")
    result: Result | None = None
    problems: list[str] = []
    for attempt in range(1, attempts + 1):
        result = executor.run(action, check.inputs, check.route)
        problems = _judge(check, result)
        if not problems:
            return Verification(check, True, f"checked with {check.action_id}: {check.reason}", result, [], attempt)
        if not result.sent:
            break
        if attempt < attempts:
            sleep(WAIT_SECONDS)
    return Verification(check, False, f"check with {check.action_id} failed", result, problems, attempts)
