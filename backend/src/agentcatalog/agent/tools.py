"""Catalog actions as LLM tools.

A catalog has hundreds of actions: too many tools for one LLM call. So the agent gets
two meta tools, and the actions it chooses become real tools while the chat goes on:

1. `search_actions(query)`: find actions by words (name, id, category, description);
2. `use_actions(action_ids)`: load them; from the next LLM call each one is a tool whose
   parameters are the action's input JSON Schema (`invocation.input_schema`).
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from agentcatalog.catalog.invocation import input_schema
from agentcatalog.catalog.model import Action

MAX_RESULTS = 10
MAX_LOADED = 12
MAX_SCHEMA_CHARS = 12_000
MAX_DESCRIPTION = 1_000
STOP_WORDS = {"a", "an", "the", "to", "of", "for", "in", "on", "and", "or", "with", "my", "me", "him", "her", "it"}

SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_actions",
        "description": (
            "Search the product's action catalog by words, e.g. 'create contact' or 'lists'. "
            "Returns action ids with name, method, effect and visibility. Search before you act."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "a few words about the action you need"},
                "visibility": {
                    "type": "string",
                    "enum": ["any", "public", "private"],
                    "description": (
                        "optional filter: 'public' = public API, 'private' = web app API with the session; "
                        "actions labeled 'both' match either. Leave it out (or 'any') to search everything."
                    ),
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}
USE_TOOL = {
    "type": "function",
    "function": {
        "name": "use_actions",
        "description": (
            "Load actions by id so you can call them as tools (their parameters are their input schema). "
            f"Up to {MAX_LOADED} actions at a time."
        ),
        "parameters": {
            "type": "object",
            "properties": {"action_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1}},
            "required": ["action_ids"],
            "additionalProperties": False,
        },
    },
}
PLAN_TOOL = {
    "type": "function",
    "function": {
        "name": "plan_writes",
        "description": (
            "Before the first change of a request, list every change in order: first create what is missing, "
            "then use it. The app checks the plan (each action exists; each item a step needs was read or is "
            "created by an earlier step), then the user approves it once and you call the writes directly."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "properties": {
                            "action_id": {"type": "string", "description": "the catalog action that does this step"},
                            "text": {"type": "string", "description": "the change in plain words, with names"},
                            "needs": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "names of existing items this step uses (a list, a folder, an email)",
                            },
                            "creates": {"type": "string", "description": "the name of the item this step creates"},
                        },
                        "required": ["action_id", "text"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["steps"],
            "additionalProperties": False,
        },
    },
}
META_TOOLS = [SEARCH_TOOL, USE_TOOL, PLAN_TOOL]


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP_WORDS}


def _visible(action: Action, visibility: str | None) -> bool:
    """'public' or 'private' also match 'both' (the action works on either route); anything else matches all."""
    if visibility not in ("public", "private"):
        return True
    return action.visibility in (visibility, "both")


def search(actions: list[Action], query: str, visibility: str | None = None, limit: int = MAX_RESULTS) -> list[dict]:
    """Rank by words in the name and id (3 points) and in the description or category (1 point)."""
    wanted = _words(query)
    scored = []
    for action in actions:
        if not _visible(action, visibility):
            continue
        title = _words(f"{action.id.replace('_', ' ')} {action.name}")
        body = _words(f"{action.category} {action.description[:400]}")
        score = sum(3 if w in title else 1 if w in body else 0 for w in wanted)
        if score:
            scored.append((-score, action.deprecated, len(action.id), action))
    scored.sort(key=lambda item: item[:3])
    return [summary(a) for *_, a in scored[:limit]]


def summary(action: Action) -> dict[str, Any]:
    return {
        "id": action.id,
        "name": action.name,
        "method": action.method,
        "path": action.path,
        "effect": action.effect,
        "visibility": action.visibility,
        "needs_user_approval": action.requires_confirmation,
        "about": action.description[:200],
    }


def _parameters(action: Action) -> dict[str, Any]:
    schema = input_schema(action)
    if len(json.dumps(schema)) > MAX_SCHEMA_CHARS and "body" in schema["properties"]:
        schema["properties"]["body"] = {
            "type": "object",
            "description": "large body schema: see the action description; it is validated when the action runs",
        }
    return schema


MAX_TOOL_NAME = 64  # the LLM API refuses longer function names


def tool_name(action_id: str) -> str:
    """The function name of an action: its id, or for a long id a prefix + a short hash, so it stays unique
    and the agent's call can be mapped back to the action."""
    if len(action_id) <= MAX_TOOL_NAME:
        return action_id
    digest = hashlib.sha1(action_id.encode()).hexdigest()[:8]
    return f"{action_id[: MAX_TOOL_NAME - 9]}_{digest}"


def action_tool(action: Action) -> dict[str, Any]:
    notes = [f"{action.method} {action.path}", f"effect: {action.effect}", f"visibility: {action.visibility}"]
    if action.requires_confirmation:
        notes.append("changes data: the user approves it in the app before it runs")
    description = f"{action.name}. ({'; '.join(notes)})\n{action.description[:MAX_DESCRIPTION]}"
    return {
        "type": "function",
        "function": {"name": tool_name(action.id), "description": description, "parameters": _parameters(action)},
    }
