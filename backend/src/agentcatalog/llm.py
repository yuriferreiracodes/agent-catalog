"""LLM calls with structured outputs.

Every LLM answer the app uses is JSON that must follow a JSON Schema (OpenAI
"structured outputs", strict mode), so code can check it instead of parsing text.

Callers depend on the small `LLM` protocol, so tests use a fake and another provider
can be added without touching them.

The chat agent uses the Responses API with reasoning: the model thinks before it calls a
tool, which it needs to break a request into steps in the right order. (Chat Completions
does not allow function tools together with reasoning for gpt-5.4.) The agent keeps its
messages in the Chat Completions shape; `chat()` converts them on the way in and out.
"""

from __future__ import annotations

import contextlib
import json
from typing import Any, Protocol

import httpx

from agentcatalog.connections.secrets import redactor
from agentcatalog.settings import get_settings

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-5.4-nano"  # chat: 6/6 in the model check at about 1/8 of gpt-5.4 (evidence/brevo/model-check/)
DEFAULT_DISCOVERY_MODEL = "gpt-5.4"  # discovery: nano dropped 59 of 93 private endpoints as noise, gpt-5.4 6


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    name: str

    def structured(self, system: str, user: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]: ...


class ChatLLM(Protocol):
    """Chat with tool calling. Messages, tools and the answer use the Chat Completions shape:
    `{"role": "assistant", "content": ..., "tool_calls": [...]}` (plus `reasoning` items to send back)."""

    name: str

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]: ...


class OpenAIClient:
    def __init__(
        self, key: str, model: str = DEFAULT_MODEL, client: httpx.Client | None = None, reasoning_effort: str = ""
    ):
        redactor.add(key)  # never in a log line
        self._key = key
        self.model = model
        self.reasoning_effort = reasoning_effort  # chat only; "" = no reasoning parameter (older models)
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
        body: dict[str, Any] = {"model": self.model, "input": responses_input(messages), "store": False}
        if tools:
            body["tools"] = [responses_tool(t) for t in tools]
        if self.reasoning_effort:
            body["reasoning"] = {"effort": self.reasoning_effort}
        if self.reasoning_effort in ("", "none"):
            body["temperature"] = 0  # allowed only without reasoning
        else:
            # store=False keeps nothing at OpenAI; the encrypted reasoning comes back to us, and we send it
            # with the next call, so the model keeps its plan between tool calls
            body["include"] = ["reasoning.encrypted_content"]
        try:
            response = self._client.post(
                OPENAI_RESPONSES_URL, headers={"Authorization": f"Bearer {self._key}"}, json=body
            )
            response.raise_for_status()
            data = response.json()
            message = chat_message(data["output"])
            if isinstance(data.get("usage"), dict):
                message["usage"] = data["usage"]  # tokens of this call: the agent adds them up (cost)
            return message
        except httpx.HTTPStatusError as exc:
            detail = ""
            with contextlib.suppress(ValueError, KeyError, TypeError):
                detail = str(exc.response.json()["error"]["message"])[:300]
            raise LLMError(f"LLM answered HTTP {exc.response.status_code} {detail}".strip()) from None
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"LLM call failed: {exc.__class__.__name__}") from None


def responses_tool(tool: dict[str, Any]) -> dict[str, Any]:
    """Chat Completions tool -> Responses tool. `strict` is off unless asked: catalog schemas come from
    real APIs and do not follow the strict rules (the Responses API turns strict on by default)."""
    function = tool["function"]
    return {"type": "function", **function, "strict": function.get("strict", False)}


def responses_input(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chat Completions messages -> Responses input items."""
    items: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "tool":
            items.append(
                {"type": "function_call_output", "call_id": m["tool_call_id"], "output": m.get("content") or ""}
            )
        elif role == "assistant":
            items.extend(m.get("reasoning") or [])  # sent back as received
            if m.get("content"):
                items.append({"role": "assistant", "content": m["content"]})
            for call in m.get("tool_calls") or []:
                function = call["function"]
                items.append(
                    {
                        "type": "function_call",
                        "call_id": call["id"],
                        "name": function["name"],
                        "arguments": function.get("arguments") or "{}",
                    }
                )
        else:
            items.append({"role": role, "content": m.get("content") or ""})
    return items


def chat_message(output: list[dict[str, Any]]) -> dict[str, Any]:
    """Responses output items -> one Chat Completions assistant message."""
    text = "".join(
        part.get("text", "")
        for item in output
        if item.get("type") == "message"
        for part in item.get("content") or []
        if part.get("type") == "output_text"
    )
    out: dict[str, Any] = {"role": "assistant", "content": text or None}
    calls = [
        {
            "id": i["call_id"],
            "type": "function",
            "function": {"name": i["name"], "arguments": i.get("arguments") or "{}"},
        }
        for i in output
        if i.get("type") == "function_call"
    ]
    if calls:
        out["tool_calls"] = calls
    if reasoning := [i for i in output if i.get("type") == "reasoning"]:
        out["reasoning"] = reasoning
    return out


def _key() -> str:
    settings = get_settings()
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    return key if settings.llm_provider == "openai" else ""


def default_chat_llm() -> ChatLLM | None:
    """The chat agent's LLM (`LLM_MODEL`, with reasoning), or None when there is no key (the chat is off)."""
    settings = get_settings()
    if not (key := _key()):
        return None
    return OpenAIClient(key, settings.llm_model or DEFAULT_MODEL, reasoning_effort=settings.llm_reasoning_effort)


def default_llm() -> LLM | None:
    """Private discovery's LLM (`LLM_DISCOVERY_MODEL`): naming, noise, `same_as`, AI exploration. None when
    there is no key (callers then use rules). Not the chat model: a small model drops most private actions."""
    if not (key := _key()):
        return None
    return OpenAIClient(key, get_settings().llm_discovery_model or DEFAULT_DISCOVERY_MODEL)
