"""LLM calls with structured outputs.

Every LLM answer the app uses is JSON that must follow a JSON Schema (OpenAI
"structured outputs", strict mode), so code can check it instead of parsing text.

Callers depend on the small `LLM` protocol, so tests use a fake and another provider
can be added without touching them.
"""

from __future__ import annotations

import contextlib
import json
from typing import Any, Protocol

import httpx

from agentcatalog.connections.secrets import redactor
from agentcatalog.settings import get_settings

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4.1-mini"


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    name: str

    def structured(self, system: str, user: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]: ...


class ChatLLM(Protocol):
    """Chat with tool calling: returns the assistant message (OpenAI format:
    `{"role": "assistant", "content": ..., "tool_calls": [...]}`)."""

    name: str

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]: ...


class OpenAIClient:
    def __init__(self, key: str, model: str = DEFAULT_MODEL, client: httpx.Client | None = None):
        redactor.add(key)  # never in a log line
        self._key = key
        self.model = model
        self.name = f"openai:{model}"
        self._client = client or httpx.Client(timeout=120)

    def structured(self, system: str, user: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
        try:
            response = self._client.post(
                OPENAI_URL,
                headers={"Authorization": f"Bearer {self._key}"},
                json={
                    "model": self.model,
                    "temperature": 0,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": schema_name, "strict": True, "schema": schema},
                    },
                },
            )
            response.raise_for_status()
            return json.loads(response.json()["choices"][0]["message"]["content"])
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"LLM answered HTTP {exc.response.status_code}") from None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"LLM call failed: {exc.__class__.__name__}") from None

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        try:
            response = self._client.post(
                OPENAI_URL,
                headers={"Authorization": f"Bearer {self._key}"},
                json={"model": self.model, "temperature": 0, "messages": messages, "tools": tools},
            )
            response.raise_for_status()
            message = response.json()["choices"][0]["message"]
        except httpx.HTTPStatusError as exc:
            detail = ""
            with contextlib.suppress(ValueError, KeyError, TypeError):
                detail = str(exc.response.json()["error"]["message"])[:300]
            raise LLMError(f"LLM answered HTTP {exc.response.status_code} {detail}".strip()) from None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"LLM call failed: {exc.__class__.__name__}") from None
        out: dict[str, Any] = {"role": "assistant", "content": message.get("content")}
        if message.get("tool_calls"):
            out["tool_calls"] = [
                {"id": c["id"], "type": "function", "function": c["function"]} for c in message["tool_calls"]
            ]
        return out


def default_chat_llm() -> ChatLLM | None:
    llm = default_llm()
    return llm if isinstance(llm, OpenAIClient) else None


def default_llm() -> LLM | None:
    """The configured LLM, or None when there is no key (callers then use rules)."""
    settings = get_settings()
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    if settings.llm_provider != "openai" or not key:
        return None
    return OpenAIClient(key, settings.llm_model or DEFAULT_MODEL)
