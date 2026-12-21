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

`unseen` checks a read before it is sent: an id it sends must come from the chat too, also
the short path ids that `ID_FIELD` does not match (`{pid}`, `{bdid}`, `{uuid}`). A read with an
invented id is never sent: the model gets the reason instead of a 404.

`check_plan` does the same for a whole plan before the user sees it: every step must be
an action of the catalog, and every item a step needs must already exist (the chat has
read it) or be created by an earlier step. So "add Eduardo to Newsletter" without a step
that creates "Newsletter" goes back to the model, not to the user.
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel

NAME_KEYS = ("name", "title", "label")
ID_FIELD = re.compile(r"(^id$|^ids$|_ids?$|[a-z0-9](Id|Ids|ID|IDs)$)")
SUFFIX = re.compile(r"(_ids?|Ids?|IDs?)$")
PATH_ID = re.compile(r"ids?$", re.IGNORECASE)  # a path value named like an id: {id}, {listId}, {pid}, {uuid}
MAX_WALK = 2_000
MAX_VALUE = 200
MAX_VALUES = 5_000  # texts kept per chat
MIN_NAME = 3  # shorter item names are not looked for inside a step's text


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


def _kind(key: str) -> str:
    """`lists` -> list, `folders` -> folder: one word, stemmed like the user's words."""
    return next(iter(_words(_noun(key))), "")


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
        self.values: set[str] = set()  # every short text a result showed (names, emails...), case-folded
        self.kinds: dict[str, str] = {}  # item name (case-folded) -> its kind, from the key it came under
        self.kinds_read: set[str] = set()  # kinds of every collection a result showed, even an empty one

    def dump(self) -> dict[str, Any]:
        """What the chat keeps between turns (stored with the chat)."""
        return {
            "names": self.names,
            "seen": sorted(self.seen),
            "values": sorted(self.values)[:MAX_VALUES],
            "kinds": self.kinds,
            "kinds_read": sorted(self.kinds_read),
        }

    @classmethod
    def load(cls, data: dict[str, Any] | None) -> ChatItems:
        items = cls()
        data = data or {}
        items.names = dict(data.get("names") or {})
        items.seen = set(data.get("seen") or [])
        items.values = set(data.get("values") or [])
        items.kinds = dict(data.get("kinds") or {})
        items.kinds_read = set(data.get("kinds_read") or [])
        return items

    @classmethod
    def from_messages(cls, messages: list[dict[str, Any]], base: ChatItems | None = None) -> ChatItems:
        """`base`: what the chat kept from the full results; the messages hold results cut for the LLM
        (a cut result is not valid JSON), so they only add what `base` may miss in an old chat."""
        items = cls.load(base.dump()) if base else cls()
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
        self._walk(response, 0, "")
        # a write answers with the new id only: the name is the one the write sent
        new_id = _id_text(response.get("id")) if isinstance(response, dict) else None
        body = inputs.get("body") if isinstance(inputs.get("body"), dict) else {}
        name = next((body[k] for k in NAME_KEYS if isinstance(body.get(k), str)), None)
        if new_id and name and new_id not in self.names:
            self.names[new_id] = name

    def _walk(self, value: Any, count: int, kind: str) -> int:
        """`kind`: the key the value came under, as one word (`{"lists": [...]}` -> list)."""
        if count > MAX_WALK:
            return count
        if isinstance(value, str) and len(value) <= MAX_VALUE:
            self.values.add(value.casefold())
        if isinstance(value, dict):
            item_id = _id_text(value.get("id"))
            if item_id is not None:
                self.seen.add(item_id)
                name = next((value[k] for k in NAME_KEYS if isinstance(value.get(k), str) and value[k]), None)
                if name:
                    self.names.setdefault(item_id, name)
                    if kind:
                        self.kinds.setdefault(name.casefold(), kind)
            for key, child in value.items():
                if (ID_FIELD.search(key) or PATH_ID.search(key)) and key != "id":
                    for v in child if isinstance(child, list) else [child]:
                        if (text := _id_text(v)) is not None:
                            self.seen.add(text)
                if isinstance(child, list) and (child_kind := _kind(key)):
                    self.kinds_read.add(child_kind)  # `{"folders": []}`: the account has no folder
                count = self._walk(child, count + 1, _kind(key) if isinstance(child, list | dict) else kind)
        elif isinstance(value, list):
            for child in value:
                count = self._walk(child, count + 1, kind)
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


def unseen(inputs: dict[str, Any], items: ChatItems, user_text: str) -> list[str]:
    """For a read: ids that no result in this chat showed and the user did not give."""
    path = inputs.get("path") if isinstance(inputs.get("path"), dict) else {}
    pairs = [(field, _id_text(v)) for field, v in path.items() if PATH_ID.search(field)]
    pairs += references({"query": inputs.get("query"), "body": inputs.get("body")})
    said = user_text.casefold()
    return [
        f"{field} {value} was not read in this chat and the user did not give it: read the item first, never invent ids"
        for field, value in pairs
        if value is not None
        and value not in items.seen
        and value not in items.names
        and value.casefold() not in items.values
        and value.casefold() not in said
    ]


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


class PlanStep(BaseModel):
    action_id: str = ""
    text: str
    needs: list[str] = []  # names of items this step uses (a list, a folder, a contact's email...)
    creates: str | None = None  # the name of the item this step creates


def plan_steps(raw: Any) -> list[PlanStep]:
    steps = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, str) and item.strip():
            steps.append(PlanStep(text=item.strip()))
        elif isinstance(item, dict) and str(item.get("text") or "").strip():
            needs = item.get("needs") if isinstance(item.get("needs"), list) else []
            creates = item.get("creates")
            steps.append(
                PlanStep(
                    action_id=str(item.get("action_id") or ""),
                    text=str(item["text"]).strip(),
                    needs=[str(n) for n in needs if str(n).strip()],
                    creates=str(creates) if creates else None,
                )
            )
    return steps


def user_named(text: str, kinds: set[str]) -> list[tuple[str, str]]:
    """(kind, name) the user named with a kind the chat knows: "the Newsletter list" -> (list, Newsletter),
    "a list called VIP Customers" -> (list, VIP Customers), "in the 'Partners' folder" -> (folder, Partners).

    A name is a run of capitalized words right before the kind word (after a lowercase word, so the
    first word of a sentence is not taken), or right after it (after an optional "called"/"named").
    Lowercase names are not found: then nothing is checked."""
    tokens = re.findall(r"[A-Za-z0-9][\w'’-]*", text.replace('"', " ").replace("'", " "))
    found: list[tuple[str, str]] = []
    for i, token in enumerate(tokens):
        kind = _kind(token)
        if kind not in kinds or not token[0].islower():
            continue
        before: list[str] = []
        j = i - 1
        while j >= 0 and tokens[j][0].isupper():
            before.insert(0, tokens[j])
            j -= 1
        after: list[str] = []
        k = i + 1
        if k < len(tokens) and tokens[k].lower() in ("called", "named"):
            k += 1
        while k < len(tokens) and tokens[k][0].isupper():
            after.append(tokens[k])
            k += 1
        name = before if before and j >= 0 else after
        if name:
            found.append((kind, " ".join(name)))
    return found


def _named_in(text: str, items: ChatItems) -> list[str]:
    """Names of read items that appear, as whole words, in a step's text (case-folded)."""
    low = text.casefold()
    return [n for n in items.kinds if len(n) >= MIN_NAME and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", low)]


def _read_id(need: str, items: ChatItems) -> bool:
    """`folder 1`, `list #7` or `7`: an item named by an id the chat has read."""
    words = need.split()
    return 0 < len(words) <= 3 and words[-1].lstrip("#") in items.seen


def created_kind(method: str, path: str) -> str:
    """The kind of item a POST creates, from its path: `POST /contacts/folders` -> folder."""
    if method != "POST":
        return ""
    static = [part for part in path.split("/") if part and not part.startswith("{")]
    return _kind(static[-1]) if static else ""


def _extra_item(step: PlanStep, kind: str, items: ChatItems, user_text: str, said: set[str]) -> str | None:
    """A step that creates an item the user did not ask for, when the account may already have one.

    Allowed: a kind the user mentioned ("in the Partners folder"); an item the user named under
    another word ("Add Ana (ana@example.com)..." creates a contact); a kind the chat read and found
    empty. Not allowed: a folder "Newsletter" for "the Newsletter list" without reading the folders."""
    if not step.creates or not kind or kind in said:
        return None
    name = step.creates.strip().casefold()
    named_as = {n.casefold(): k for k, n in user_named(user_text, items.kinds_read | set(items.kinds.values()))}
    if name in user_text.casefold() and named_as.get(name, kind) == kind:
        return None
    if kind not in items.kinds_read:
        return (
            f"creates a {kind} the user did not ask for. Read the existing {kind}s first and use one; "
            f"create a new {kind} only if there is none"
        )
    existing = sorted({n for n in items.names.values() if items.kinds.get(n.casefold()) == kind})
    if existing:
        return (
            f"creates a {kind} the user did not ask for, but the account has some: use one ({', '.join(existing[:3])})"
        )
    return None


def check_plan(
    steps: list[PlanStep],
    items: ChatItems,
    effects: dict[str, str],
    user_text: str = "",
    kinds: dict[str, str] | None = None,
) -> list[str]:
    """What is wrong with a plan, step by step (empty: the plan can go to the user).
    `kinds`: action id -> the kind of item it creates (see `created_kind`)."""
    said = _words(user_text)
    found: list[str] = []
    created: set[str] = set()
    for number, step in enumerate(steps, 1):
        if not step.action_id:
            found.append(f"step {number}: give the action_id of the catalog action that does it")
        elif step.action_id not in effects:
            found.append(
                f"step {number}: {step.action_id} is not in the catalog. Search for another action; "
                "if none can do it, tell the user what is not possible"
            )
        # items the step text names, even when the model left them out of `needs`
        needs = [*step.needs, *(n for n in _named_in(step.text, items) if n not in map(str.casefold, step.needs))]
        for need in needs:
            key = need.strip().casefold()
            kind = items.kinds.get(key)
            if kind and kind in said and not _words(need) <= said:
                found.append(
                    f"step {number} uses the {kind} '{need}', but the user asked for another {kind}. "
                    f"Use the {kind} the user named; if it does not exist, add a step before that creates it"
                )
            elif need not in step.needs:
                continue  # found in the text: it exists, only the kind rule applies
            elif key and key not in items.values and key not in created and not _read_id(key, items):
                found.append(
                    f"step {number} needs '{need}', which no result in this chat shows and no earlier step "
                    "creates. If you have not read it yet, read it. If it does not exist, search for the action "
                    "that creates it and add that step before: do not ask in text, approving the plan is the "
                    "user's yes. Only if no action can create it, tell the user"
                )
        if extra := _extra_item(step, (kinds or {}).get(step.action_id, ""), items, user_text, said):
            found.append(f"step {number} {extra}")
        if step.creates:
            created.add(step.creates.strip().casefold())
    # the whole request: each item the user named (with its kind) shows up in some step
    covered = " ".join(f"{s.text} {' '.join(s.needs)} {s.creates or ''}" for s in steps).casefold()
    for kind, name in user_named(user_text, items.kinds_read | set(items.kinds.values())):
        if name.casefold() not in covered:
            found.append(
                f"the plan leaves out the {kind} '{name}' the user asked for. Cover the whole request: "
                f"if the {kind} does not exist, add a step that creates it first, then use it"
            )
    return found
