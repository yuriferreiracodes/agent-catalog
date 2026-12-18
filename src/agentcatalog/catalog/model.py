"""Catalog data model.

One `Action` = one business action a user can perform in the product, regardless of
whether it is reachable through the documented public API, only through the
signed-in web app (private), or both.

The full action (with request/response schemas) is what an agent needs to *execute*.
The compact `ActionSummary` is what an agent needs to *search*.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Visibility = Literal["public", "private", "both"]
Effect = Literal["read", "write", "delete"]
ReplayStatus = Literal["not_run", "passed", "failed"]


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

    def summary(self) -> "ActionSummary":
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
