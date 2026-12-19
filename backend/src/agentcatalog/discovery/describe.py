"""Name, describe and classify captured endpoints.

For each endpoint we need: a stable id, a name and description an agent can search,
a category, whether it is a *business* action (not tracking or UI plumbing), and
whether it is the same action as a documented public one (`same_as`, which makes it
`both`).

* With an LLM key (`OPENAI_API_KEY`): the LLM gets a value-free outline of each
  endpoint and a short list of public actions that look related, and answers in a
  fixed JSON schema. Its answer is checked: `same_as` must be one of the candidates
  with the same HTTP method, ids are made safe and unique.
* Without a key: simple rules from the path (still useful, less precise).

The LLM never sees captured values, cookies or headers.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from agentcatalog.catalog.model import Action
from agentcatalog.discovery.endpoints import Endpoint, heuristic_id, path_words, snake
from agentcatalog.settings import get_settings

log = logging.getLogger(__name__)

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4.1-mini"
BATCH = 15
CANDIDATES = 8
NOISE = re.compile(
    r"track|analytic|telemetry|beacon|pixel|collect|sentry|heartbeat|health|feature[-_]?(toggle|flag)|"
    r"banner|sidebar|onboarding|tour|survey|experiment|consent|log(s|ging)?$|"
    r"cdn-cgi|challenge|/rum\b|/rec/|sockjs|socket|live-?updates|\.json$",
    re.IGNORECASE,
)


@dataclass
class Description:
    id: str
    name: str
    description: str
    category: str
    business: bool
    same_as: str | None = None


DescribeFn = Callable[[list[Endpoint], list[Action]], tuple[list[Description], str]]


# -- candidates: public actions that look related ------------------------------------


def _tokens(text: str) -> set[str]:
    words = {w for w in re.split(r"[^a-z0-9]+", snake(text)) if len(w) > 2}
    return words | {w[:-1] for w in words if w.endswith("s")}


def candidates(endpoint: Endpoint, public: list[Action], limit: int = CANDIDATES) -> list[Action]:
    words = _tokens(" ".join(path_words(endpoint)))
    scored = []
    for action in public:
        overlap = len(words & _tokens(action.path))  # names are too loose ("list" is everywhere)
        if overlap:
            scored.append((overlap + (action.method == endpoint.method), action.id, action))
    return [a for *_, a in sorted(scored, key=lambda s: (-s[0], s[1]))[:limit]]


# -- without an LLM -------------------------------------------------------------------


def describe_with_rules(endpoints: list[Endpoint], public: list[Action]) -> tuple[list[Description], str]:
    out = []
    for endpoint in endpoints:
        action_id = heuristic_id(endpoint)
        words = path_words(endpoint)
        out.append(
            Description(
                id=action_id,
                name=action_id.replace("_", " ").capitalize(),
                description=f"Web app call {endpoint.method} {endpoint.path} (named by rules, not reviewed by an LLM).",
                category=snake(words[0]) if words else "general",
                business=not NOISE.search(f"{endpoint.base_url}{endpoint.path}"),
            )
        )
    return out, "rules"


# -- with an LLM ----------------------------------------------------------------------

SYSTEM = """You turn network calls captured in a SaaS web app into a catalog of actions for an AI agent.
For each endpoint answer:
- id: snake_case, starts with a verb (list_, get_, create_, update_, delete_, search_, send_...), max 60 chars.
- name: short title in plain English, e.g. "List contact lists and segments".
- description: one or two sentences: what a user gets or changes, and the main inputs.
- category: one lowercase word or two joined by _, the product area (contacts, campaigns, settings...).
- business: true if a user would ask an agent to do this (read or change product data or settings);
  false for tracking, analytics, feature flags, UI layout, banners, notifications counters, health checks.
- same_as: the id of a candidate public action that does the SAME thing on the same data with the same
  HTTP method, or null. Be strict: similar is not the same.
Use only the information given. Answer for every endpoint, keep the given index."""

RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["endpoints"],
    "properties": {
        "endpoints": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["index", "id", "name", "description", "category", "business", "same_as"],
                "properties": {
                    "index": {"type": "integer"},
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "category": {"type": "string"},
                    "business": {"type": "boolean"},
                    "same_as": {"type": ["string", "null"]},
                },
            },
        }
    },
}


def _prompt(batch: list[tuple[int, Endpoint]], public: list[Action]) -> str:
    items = []
    for index, endpoint in batch:
        related = [
            {"id": a.id, "method": a.method, "path": a.path, "name": a.name} for a in candidates(endpoint, public)
        ]
        items.append({"index": index, **endpoint.outline(), "candidate_public_actions": related})
    return json.dumps({"endpoints": items}, ensure_ascii=False)


def _ask(client: httpx.Client, model: str, key: str, content: str) -> list[dict[str, Any]]:
    response = client.post(
        OPENAI_URL,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": model,
            "temperature": 0,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "endpoints", "strict": True, "schema": RESPONSE_SCHEMA},
            },
        },
    )
    response.raise_for_status()
    return json.loads(response.json()["choices"][0]["message"]["content"])["endpoints"]


def _checked(answer: dict[str, Any], endpoint: Endpoint, public: list[Action], fallback: Description) -> Description:
    """Trust the LLM's words, not its ids: `same_as` must be a real candidate with the same method."""
    allowed = {a.id for a in candidates(endpoint, public) if a.method == endpoint.method}
    same_as = answer.get("same_as") if answer.get("same_as") in allowed else None
    return Description(
        id=snake(str(answer.get("id") or "")) or fallback.id,
        name=str(answer.get("name") or fallback.name)[:120],
        description=str(answer.get("description") or fallback.description)[:600],
        category=snake(str(answer.get("category") or "")) or fallback.category,
        business=bool(answer.get("business", fallback.business)),
        same_as=same_as,
    )


def describe_with_llm(
    endpoints: list[Endpoint], public: list[Action], key: str, model: str, client: httpx.Client | None = None
) -> tuple[list[Description], str]:
    fallback, _ = describe_with_rules(endpoints, public)
    out = list(fallback)
    client = client or httpx.Client(timeout=120)
    indexed = list(enumerate(endpoints))
    for start in range(0, len(indexed), BATCH):
        batch = indexed[start : start + BATCH]
        try:
            answers = _ask(client, model, key, _prompt(batch, public))
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            # keep the rule-based names for this batch; the run says so
            log.warning("LLM batch failed (%s): using rule-based names", exc.__class__.__name__)
            continue
        for answer in answers:
            i = answer.get("index")
            if isinstance(i, int) and 0 <= i < len(endpoints):
                out[i] = _checked(answer, endpoints[i], public, fallback[i])
    return out, f"llm:{model}"


def default_describe(endpoints: list[Endpoint], public: list[Action]) -> tuple[list[Description], str]:
    settings = get_settings()
    if settings.openai_api_key is None or not settings.openai_api_key.get_secret_value():
        return describe_with_rules(endpoints, public)
    return describe_with_llm(
        endpoints, public, settings.openai_api_key.get_secret_value(), settings.llm_model or DEFAULT_MODEL
    )
