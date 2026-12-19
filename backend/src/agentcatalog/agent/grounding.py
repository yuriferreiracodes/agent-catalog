"""Id checks before a write: every id the agent sends must come from this chat.

The model reads a product's items (lists, folders, segments, templates...) and then
sends their ids in a write. A model can pick the wrong item: it read only "My first
list", the user asked for "Newsletter", and it sent the first list's id anyway. A rule
in the prompt does not stop that, so this module checks each write before the user
is asked to approve it. It knows nothing about any product:

* `ChatItems` collects `id -> name` from every tool result in the chat (any object with
  an id and a name, title or label), and the ids that writes returned (with the name
  the write sent, so a list the agent just created is known);
* `references` finds the id fields of a write's inputs (`listIds`, `folderId`, a path
  `{templateId}`...);
* `problems` says what is wrong: an id never seen in the chat (invented), or an item
  whose name the user did not say although the user named that kind of item ("add him
  to the Newsletter list" names a list, so `listIds` must point to "Newsletter").

The agent sends a write with a problem back to the model once. If the model sends the
same call again, it goes to the user with the warning on the approval card.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel

NAME_KEYS = ("name", "title", "label")
ID_FIELD = re.compile(r"(^id$|^ids$|_ids?$|[a-z0-9](Id|Ids|ID|IDs)$)")
SUFFIX = re.compile(r"(_ids?|Ids?|IDs?)$")
MAX_WALK = 2_000


class Ref(BaseModel):
    """One id a write sends, as the approval card shows it."""

    field: str
    id: str
    name: str | None = None
    warning: str | None = None


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words}


def _noun(field: str) -> str:
    """`listIds` -> list, `folder_id` -> folder, `templateId` -> template, `id` -> ''."""
    base = SUFFIX.sub("", field)
    parts = re.findall(r"[A-Z]?[a-z0-9]+", base.replace("_", " ").replace("-", " ")) or [base]
    return parts[-1].lower() if base else ""


def _json_in(text: str) -> Any:
    """A tool result is JSON, sometimes after a short note line."""
    start = text.find("{")
    if start < 0:
        return None
    try:
        return json.loads(text[start:])
    except ValueError:
        return None


def _id_text(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) or (isinstance(value, str) and 0 < len(value) <= 64):
        return str(value)
    return None


class ChatItems:
    """What this chat has seen: item names by id, and every id any result returned."""

    def __init__(self) -> None:
        self.names: dict[str, str] = {}
        self.seen: set[str] = set()

    @classmethod
    def from_messages(cls, messages: list[dict[str, Any]]) -> ChatItems:
        items = cls()
        args: dict[str, dict[str, Any]] = {}
        for message in messages:
            for call in message.get("tool_calls") or []:
                parsed = _json_in(call.get("function", {}).get("arguments") or "")
                args[call.get("id", "")] = parsed if isinstance(parsed, dict) else {}
            if message.get("role") == "tool":
                result = _json_in(str(message.get("content") or ""))
                if isinstance(result, dict):
                    items.add_result(result, args.get(message.get("tool_call_id", ""), {}))
        return items

    def add_result(self, result: dict[str, Any], inputs: dict[str, Any]) -> None:
        response = result.get("response")
        self._walk(response, 0)
        # a write answers with the new id only: the name is the one the write sent
        new_id = _id_text(response.get("id")) if isinstance(response, dict) else None
        body = inputs.get("body") if isinstance(inputs.get("body"), dict) else {}
        name = next((body[k] for k in NAME_KEYS if isinstance(body.get(k), str)), None)
        if new_id and name and new_id not in self.names:
            self.names[new_id] = name

    def _walk(self, value: Any, count: int) -> int:
        if count > MAX_WALK:
            return count
        if isinstance(value, dict):
            item_id = _id_text(value.get("id"))
            if item_id is not None:
                self.seen.add(item_id)
                name = next((value[k] for k in NAME_KEYS if isinstance(value.get(k), str) and value[k]), None)
                if name:
                    self.names.setdefault(item_id, name)
            for key, child in value.items():
                if ID_FIELD.search(key) and key != "id":
                    for v in child if isinstance(child, list) else [child]:
                        if (text := _id_text(v)) is not None:
                            self.seen.add(text)
                count = self._walk(child, count + 1)
        elif isinstance(value, list):
            for child in value:
                count = self._walk(child, count + 1)
        return count


def references(inputs: dict[str, Any]) -> list[tuple[str, str]]:
    """(field, id) for each id field in the path, query and top level of the body."""
    found: list[tuple[str, str]] = []
    for part in ("path", "query", "body"):
        values = inputs.get(part)
        if not isinstance(values, dict):
            continue
        for key, value in values.items():
            if not ID_FIELD.search(key):
                continue
            for v in value if isinstance(value, list) else [value]:
                if (text := _id_text(v)) is not None:
                    found.append((key, text))
    return found


def check(inputs: dict[str, Any], items: ChatItems, user_text: str) -> list[Ref]:
    """Each id of a write, with its name and a warning when it is wrong."""
    said = _words(user_text)
    refs = []
    for field, item_id in references(inputs):
        name = items.names.get(item_id)
        warning = None
        if item_id not in items.seen and item_id not in items.names and item_id not in said:
            warning = f"{field} {item_id} was not read in this chat: read it first, never invent ids"
        elif name and (noun := _noun(field)) and noun in said and not _words(name) <= said:
            warning = (
                f"{field} {item_id} is '{name}', but the user did not name it. "
                f"Use the {noun} the user named; if it does not exist, create it or tell the user"
            )
        refs.append(Ref(field=field, id=item_id, name=name, warning=warning))
    return refs


def problems(refs: list[Ref]) -> list[str]:
    return [r.warning for r in refs if r.warning]


def summarize(action_name: str, inputs: dict[str, Any], refs: list[Ref]) -> str:
    """One plain line for the approval card: the action and what it sends, ids as names.
    Built from the call itself (not written by the model), so it is what will run."""
    named = {(r.field, r.id): r for r in refs}
    parts = []
    for part in ("path", "body"):
        values = inputs.get(part)
        if not isinstance(values, dict):
            continue
        for key, value in values.items():
            if ID_FIELD.search(key):
                ids = value if isinstance(value, list) else [value]
                shown = []
                for v in ids:
                    ref = named.get((key, str(v)))
                    shown.append(f"{ref.name} ({v})" if ref and ref.name else str(v))
                parts.append(f"{_noun(key) or key}: {', '.join(shown)}")
            elif isinstance(value, str | int | float) and not isinstance(value, bool) and str(value):
                parts.append(f"{key}: {value}")
    return f"{action_name} · " + " · ".join(parts[:6]) if parts else action_name
