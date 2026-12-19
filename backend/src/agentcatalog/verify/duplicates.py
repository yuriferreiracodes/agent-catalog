"""Find duplicate actions in a catalog.

An agent picks actions by id and by name. Duplicates make it call the wrong one, or
call the same thing twice.

* `same_id` (error): two actions share an id; one of them cannot be addressed.
* `same_endpoint` (error): two actions call the same method + path template
  (`/contacts/{id}` == `/contacts/{identifier}`). A private action that matches a
  public one should have been merged into it as `both`. The base URL is part of the key:
  web apps call many internal APIs, and `GET /plan` on two hosts is two endpoints.
* `same_name` (warning): two different endpoints with the same name. Not wrong, but an
  agent searching by name cannot tell them apart.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from agentcatalog.catalog.classify import path_signature
from agentcatalog.catalog.model import Action

Kind = Literal["same_id", "same_endpoint", "same_name"]
ERRORS: tuple[Kind, ...] = ("same_id", "same_endpoint")


@dataclass
class Duplicate:
    kind: Kind
    key: str
    action_ids: list[str]

    @property
    def is_error(self) -> bool:
        return self.kind in ERRORS


def _groups(actions: list[Action], kind: Kind, key_of) -> list[Duplicate]:
    groups: dict[str, list[str]] = defaultdict(list)
    for action in actions:
        groups[key_of(action)].append(action.id)
    return [Duplicate(kind, key, sorted(ids)) for key, ids in sorted(groups.items()) if len(ids) > 1]


def _endpoint(action: Action) -> str:
    return f"{action.method} {action.base_url.rstrip('/').lower()}{path_signature(action.path)}"


def find_duplicates(actions: list[Action]) -> list[Duplicate]:
    return (
        _groups(actions, "same_id", lambda a: a.id)
        + _groups(actions, "same_endpoint", _endpoint)
        + _groups(actions, "same_name", lambda a: a.name.strip().lower())
    )
