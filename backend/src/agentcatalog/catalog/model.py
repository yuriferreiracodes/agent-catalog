"""Catalog data model.

One `Action` = one business action a user can perform in the product, regardless of
whether it is reachable through the documented public API, only through the
signed-in web app (private), or both.

The full action (with request/response schemas) is what an agent needs to *execute*.
The compact `ActionSummary` is what an agent needs to *search*.

How to call an action (URL, where each input goes, which credential to add) is in
`invocation.py`; how public and private actions are matched is in `classify.py`.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

Visibility = Literal["public", "private", "both"]
Effect = Literal["read", "write", "delete"]
# unverified: the product accepted a change, but no read action could show it
ReplayStatus = Literal["not_run", "passed", "failed", "unverified"]


class Parameter(BaseModel):
    name: str
    location: Literal["path", "query", "header", "cookie"] = Field(alias="in")
    required: bool = False
    description: str = ""
    schema_: dict[str, Any] = Field(default_factory=dict, alias="schema")

    model_config = {"populate_by_name": True}


class RequestBody(BaseModel):
    required: bool = False
    description: str = ""
    content_type: str = "application/json"
    # every declared media type -> schema (most specs declare one)
    content: dict[str, dict[str, Any]] = Field(default_factory=dict)


class Response(BaseModel):
    description: str = ""
    # media type -> schema; empty for bodiless responses (204 etc.)
    content: dict[str, dict[str, Any]] = Field(default_factory=dict)


class Source(BaseModel):
    """Where we learned about the action. A `both` action has one of each kind."""

    kind: Literal["openapi", "capture"]
    ref: str  # spec URL or capture file path
    operation_id: str | None = None


class Replay(BaseModel):
    status: ReplayStatus = "not_run"
    by_fresh_agent: bool = False
    evidence: str | None = None  # path under evidence/replays
    verified_at: str | None = None
    note: str = ""


class Action(BaseModel):
    id: str
    name: str
    description: str = ""
    category: str = "general"
    visibility: Visibility
    effect: Effect
    method: str
    base_url: str
    path: str
    auth: list[str] = Field(default_factory=list)  # e.g. ["api-key"] or ["session"]
    parameters: list[Parameter] = Field(default_factory=list)
    request_body: RequestBody | None = None
    responses: dict[str, Response] = Field(default_factory=dict)
    deprecated: bool = False
    sources: list[Source] = Field(default_factory=list)
    # for private actions: things replay has to take care of (csrf header, etc.)
    replay_hints: dict[str, Any] = Field(default_factory=dict)
    replay: Replay = Field(default_factory=Replay)

    @property
    def requires_confirmation(self) -> bool:
        """Anything that changes data must be confirmed by the user before an agent runs it."""
        return self.effect != "read"

    def summary(self) -> ActionSummary:
        return ActionSummary(
            id=self.id,
            name=self.name,
            category=self.category,
            visibility=self.visibility,
            effect=self.effect,
            method=self.method,
            path=self.path,
            replay=self.replay.status,
        )


class ActionSummary(BaseModel):
    id: str
    name: str
    category: str
    visibility: Visibility
    effect: Effect
    method: str
    path: str
    replay: ReplayStatus = "not_run"


class AuthMethod(BaseModel):
    id: str  # e.g. "api-key", "oauth2", "session"
    kind: Literal["apiKey", "http", "oauth2", "openIdConnect", "session"]
    location: str = ""  # header / query / cookie
    name: str = ""  # header or param name
    description: str = ""
    how_to_get: str = ""


class CatalogMeta(BaseModel):
    product: str
    product_url: str
    generated_at: str
    spec_sources: list[str] = Field(default_factory=list)
    auth_methods: list[AuthMethod] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    # set when the catalog comes from (or is exported out of) the database
    version: int | None = None
    content_hash: str | None = None

    @property
    def slug(self) -> str:
        return product_slug(self.product)


def count_by_visibility(actions: list[Action]) -> dict[str, int]:
    """{"total": 324, "public": 300, "both": 24, ...} for catalog metadata."""
    counts: dict[str, int] = {"total": len(actions)}
    for action in actions:
        counts[action.visibility] = counts.get(action.visibility, 0) + 1
    return counts


def product_slug(name: str) -> str:
    """'Brevo' -> 'brevo', 'Acme Cloud' -> 'acme-cloud'. Used for folder names and DB keys."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "product"
