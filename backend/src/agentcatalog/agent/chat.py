"""The catalog-driven chat agent.

A new chat is a **fresh agent**: it knows only the system prompt and the catalog tools,
nothing from discovery. It finds actions with `search_actions`, loads them with
`use_actions`, and calls them as tools. Every call goes through the executor (HTTP only,
replay evidence with `by_fresh_agent: true`).

Reads run at once. An action that changes data does not run: the chat waits, and the user
approves or declines it in the app (`confirm`). Only then does it run (or not), and the
LLM gets the result. A new message while waiting counts as "declined".
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.agent.grounding import (
    ChatItems,
    Ref,
    check,
    check_plan,
    created_kind,
    plan_steps,
    problems,
    summarize,
    unseen,
)
from agentcatalog.agent.tools import MAX_LOADED, META_TOOLS, action_tool, search, summary, tool_name
from agentcatalog.catalog.model import Action
from agentcatalog.catalog.repository import CatalogRepository, NotFound
from agentcatalog.connections.secrets import redactor
from agentcatalog.llm import ChatLLM, LLMError
from agentcatalog.replay.executor import Result
from agentcatalog.replay.service import AgentRequest, ReplayRecord, ReplayService

CHATS = "chats"
MAX_ROUNDS = 20  # LLM calls per user message (search, read, plan, fix the plan...)
MAX_RESULT_CHARS = 6_000

# (action_id, inputs, confirmed) -> evidence record + raw result
Runner = Callable[[str, dict[str, Any], bool], Awaitable[tuple[ReplayRecord, Result]]]

SYSTEM = """You act in {product} for the user, only through the catalog actions. You know nothing about the account
   until you read it.
1. Goal: write down every fact that must be true at the end (e.g. "list Newsletter exists", "contact X exists", "X is
   in Newsletter").
2. Find actions: search_actions with simple words, then use_actions to load them. Read each action's REQUIRED fields.
3. Dependencies: every required id (folderId, listIds...) is a dependency. For each one, find an action that reads it
   or creates it.
4. Read first: read every item the user named and every dependency. Match names exactly (ignore case). Never use a
   different item instead.
5. Missing item the user named: create it, never replace it with an existing one. Missing dependency the user did not
   name (e.g. a folder): use the first existing one, or create it if none exist.
6. Plan: call plan_writes ONCE with ALL changes in dependency order (creates first, then uses). Each step names the
   items it creates and needs.
7. Do not ask the user in text whether to create or continue: approving the plan is their yes. Never drop part of the
   request.
8. Execute the steps in order. Take each new id from the result of the step that created it. Never invent ids.
9. If a step fails, stop, and say what failed and what is already done. If the user declines, do not retry.
10. Answer in 2-3 sentences: what you did, and how each result was checked. Catalog: {count} actions. Categories:
   {categories}. Today: {today}."""


class Pending(BaseModel):
    call_id: str
    action_id: str
    name: str
    effect: str
    visibility: str
    method: str
    path: str
    inputs: dict[str, Any]
    refs: list[Ref] = Field(default_factory=list)  # the ids it sends, with names and warnings
    summary: str = ""  # one plain line, built from the call
    steps: list[str] = Field(default_factory=list)  # a plan (action_id "plan_writes"): the changes, in words


class Step(BaseModel):
    """What the user sees: messages and every tool call with its outcome."""

    kind: Literal["user", "assistant", "search", "load", "action", "plan", "declined", "blocked", "error"]
    text: str = ""
    action_id: str | None = None
    outcome: str | None = None
    status: str | None = None  # replay status: passed / failed / unverified
    replay_id: str | None = None
    check: str | None = None
    route: str | None = None


class Waiting(BaseModel):
    order: list[str]  # tool call ids, in the order of the assistant message
    results: dict[str, str] = Field(default_factory=dict)  # call id -> tool message content
    pending: list[Pending] = Field(default_factory=list)


class Usage(BaseModel):
    """LLM tokens a chat used, from the provider's answers: the cost of a request."""

    calls: int = 0
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0

    def add(self, usage: dict[str, Any] | None) -> None:
        if not usage:
            return
        self.calls += 1
        self.input_tokens += int(usage.get("input_tokens") or 0)
        self.cached_input_tokens += int((usage.get("input_tokens_details") or {}).get("cached_tokens") or 0)
        self.output_tokens += int(usage.get("output_tokens") or 0)
        self.reasoning_tokens += int((usage.get("output_tokens_details") or {}).get("reasoning_tokens") or 0)


class Chat(BaseModel):
    id: str
    product: str
    created_at: str
    model: str
    messages: list[dict[str, Any]] = Field(default_factory=list)  # OpenAI format, system first
    loaded: list[str] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    waiting: Waiting | None = None
    blocked: list[str] = Field(default_factory=list)  # writes sent back once for bad ids
    plan_approved: bool = False  # the user approved this request's plan: its writes run without a new click
    plan_actions: list[str] = Field(default_factory=list)  # the steps of that plan not run yet (one per step)
    facts: dict[str, Any] = Field(default_factory=dict)  # ChatItems from the FULL results (the LLM gets them cut)
    usage: Usage = Field(default_factory=Usage)


class ChatView(BaseModel):
    id: str
    product: str
    created_at: str
    model: str
    loaded: list[str]
    steps: list[Step]
    pending: list[Pending]
    usage: Usage = Field(default_factory=Usage)


def view(chat: Chat) -> ChatView:
    return ChatView(
        id=chat.id,
        product=chat.product,
        created_at=chat.created_at,
        model=chat.model,
        loaded=chat.loaded,
        steps=chat.steps,
        pending=chat.waiting.pending if chat.waiting else [],
        usage=chat.usage,
    )


def new_chat(product: str, actions: list[Action], model: str) -> Chat:
    categories = sorted({a.category for a in actions})
    system = SYSTEM.format(
        product=product,
        count=len(actions),
        categories=", ".join(categories[:60]),
        today=datetime.now(UTC).date().isoformat(),
    )
    return Chat(
        id=uuid.uuid4().hex,
        product=product,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        model=model,
        messages=[{"role": "system", "content": system}],
    )


def _json(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) > MAX_RESULT_CHARS:
        text = text[:MAX_RESULT_CHARS] + f"... (cut, {len(text)} chars)"
    return redactor.redact(text)  # a known secret never reaches the LLM


def tool_result(record: ReplayRecord, result: Result, refs: list[Ref] | None = None) -> str:
    """What the LLM gets back: the real answer (it needs ids and names), cut, with secrets removed."""
    call = result.call
    payload: dict[str, Any] = {
        "outcome": result.outcome,
        "message": result.message,
        "http_status": call.status if call else None,
        "result": record.status,
    }
    if record.verification:
        payload["check"] = ("passed: " if record.verification.passed else "failed: ") + record.verification.message
        if record.verification.problems:
            payload["check_problems"] = record.verification.problems
    if refs:
        payload["ids_used"] = [{"field": r.field, "id": r.id, "name": r.name} for r in refs]
    if call and call.body is not None:
        payload["response"] = call.body
    return _json(payload)


class Agent:
    def __init__(self, llm: ChatLLM, actions: list[Action], run: Runner, max_rounds: int = MAX_ROUNDS):
        self.llm = llm
        self.actions = actions
        self.by_id = {a.id: a for a in actions}
        self.by_tool = {tool_name(a.id): a for a in actions}  # the LLM calls an action by its tool name
        self.run = run
        self.max_rounds = max_rounds
        self._reads: dict[str, str] = {}  # the same read twice in one turn is not sent again

    async def send(self, chat: Chat, text: str) -> None:
        if chat.waiting:
            await self._resolve(chat, approve=False, reason="the user wrote a new message instead of approving")
        chat.plan_approved = False  # a plan covers one request only
        chat.plan_actions = []
        chat.messages.append({"role": "user", "content": text})
        chat.steps.append(Step(kind="user", text=text))
        await self._loop(chat)

    async def confirm(self, chat: Chat, approve: bool) -> None:
        if not chat.waiting:
            raise ValueError("nothing is waiting for approval")
        await self._resolve(chat, approve, reason="the user declined")
        await self._loop(chat)

    # -- tools ------------------------------------------------------------------------

    def _tools(self, chat: Chat) -> list[dict[str, Any]]:
        return META_TOOLS + [action_tool(self.by_id[i]) for i in chat.loaded if i in self.by_id]

    def _use(self, chat: Chat, ids: list[str]) -> str:
        known = [i for i in ids if i in self.by_id]
        unknown = [i for i in ids if i not in self.by_id]
        for action_id in known:
            if action_id in chat.loaded:
                chat.loaded.remove(action_id)
            chat.loaded.append(action_id)
        chat.loaded = chat.loaded[-MAX_LOADED:]  # the oldest go first
        chat.steps.append(Step(kind="load", text=", ".join(known) or "nothing"))
        return _json({"loaded": [summary(self.by_id[i]) for i in known], "unknown_ids": unknown})

    async def _run_action(
        self, chat: Chat, action: Action, inputs: dict[str, Any], confirmed: bool, refs: list[Ref] | None = None
    ) -> str:
        record, result = await self.run(action.id, inputs, confirmed)
        if result.call is not None and result.call.body is not None:
            facts = ChatItems.load(chat.facts)
            facts.add_result({"response": result.call.body}, inputs)
            chat.facts = facts.dump()
        chat.steps.append(
            Step(
                kind="action",
                text=result.message,
                action_id=action.id,
                outcome=result.outcome,
                status=record.status,
                replay_id=record.id if record.sent else None,
                check=record.verification.message if record.verification else None,
                route=record.route,
            )
        )
        return tool_result(record, result, refs)

    async def _call(self, chat: Chat, call: dict[str, Any], waiting: Waiting) -> None:
        call_id, name = call["id"], call["function"]["name"]
        try:
            args = json.loads(call["function"].get("arguments") or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments must be an object")
        except ValueError as exc:
            waiting.results[call_id] = _json({"error": f"bad arguments: {exc}"})
            return
        if name == "search_actions":
            found = search(self.actions, str(args.get("query", "")), args.get("visibility"))
            chat.steps.append(Step(kind="search", text=f"{args.get('query', '')} -> {len(found)} actions"))
            waiting.results[call_id] = _json({"actions": found})
        elif name == "use_actions":
            waiting.results[call_id] = self._use(chat, [str(i) for i in args.get("action_ids", [])])
        elif name == "plan_writes":
            self._plan(chat, call_id, args, waiting)
        elif (action := self.by_tool.get(name)) is None:
            waiting.results[call_id] = _json({"error": f"unknown tool {name}: use search_actions"})
        elif action.requires_confirmation:
            refs = self._refs(chat, waiting, args)
            key = f"{action.id}:{json.dumps(args, sort_keys=True)}"
            if (found := problems(refs)) and key not in chat.blocked:
                chat.blocked.append(key)  # once: the same call again goes to the user, with the warning
                chat.steps.append(Step(kind="blocked", action_id=action.id, text="; ".join(found)))
                waiting.results[call_id] = _json(
                    {"outcome": "blocked", "message": "not run, not shown to the user: fix the ids", "problems": found}
                )
                return
            if (
                chat.plan_approved
                and action.id in chat.plan_actions
                and action.effect == "write"
                and not problems(refs)
            ):
                # covered by the approved plan; a delete, a call outside the plan or with a warning still asks.
                # Each step of the plan runs once: a second call of the same action is not what was approved.
                chat.plan_actions.remove(action.id)
                waiting.results[call_id] = await self._run_action(chat, action, args, confirmed=True, refs=refs)
                if chat.steps[-1].outcome != "ok":
                    chat.plan_approved = False  # a failed step stops the plan: the next writes ask again
                return
            waiting.pending.append(
                Pending(
                    call_id=call_id,
                    action_id=action.id,
                    name=action.name,
                    effect=action.effect,
                    visibility=action.visibility,
                    method=action.method,
                    path=action.path,
                    inputs=args,
                    refs=refs,
                    summary=summarize(action.name, args, refs),
                )
            )
        else:
            key = f"{action.id}:{json.dumps(args, sort_keys=True)}"
            if key in self._reads:
                note = "You already ran this read with the same inputs. Same result below: use it, do not repeat."
                waiting.results[call_id] = f"{note}\n{self._reads[key]}"
                return
            if found := unseen(args, self._items(chat, waiting), self._said(chat)):
                chat.steps.append(Step(kind="blocked", action_id=action.id, text="; ".join(found)))
                waiting.results[call_id] = _json(
                    {"outcome": "blocked", "message": "not run: fix the ids", "problems": found}
                )
                return
            waiting.results[call_id] = self._reads[key] = await self._run_action(chat, action, args, confirmed=False)

    def _plan(self, chat: Chat, call_id: str, args: dict[str, Any], waiting: Waiting) -> None:
        """Check the plan before the user sees it; a plan with a problem goes back to the model."""
        steps = plan_steps(args.get("steps"))
        if not steps:
            waiting.results[call_id] = _json({"error": "a plan needs at least one step"})
            return
        effects = {a.id: a.effect for a in self.actions}
        said = self._said(chat)
        kinds = {a.id: created_kind(a.method, a.path) for a in self.actions}
        found = check_plan(steps, self._items(chat, waiting), effects, said, kinds)
        if found:
            # always: a plan that uses a missing item never reaches the user (a write can, with its warning)
            key = f"plan_writes:{json.dumps(args, sort_keys=True)}"
            again = key in chat.blocked
            chat.blocked.append(key)
            chat.steps.append(Step(kind="blocked", action_id="plan_writes", text="; ".join(found)))
            message = "plan not shown to the user: fix it"
            if again:
                message += ". This is the same plan again: fix it, or answer in text and say what is missing"
            waiting.results[call_id] = _json({"outcome": "blocked", "message": message, "problems": found})
            return
        waiting.pending.append(
            Pending(
                call_id=call_id,
                action_id="plan_writes",
                name="Plan",
                effect="write",
                visibility="",
                method="",
                path="",
                inputs={"actions": [s.action_id for s in steps]},
                refs=[Ref(field="plan", id=str(i), warning=w) for i, w in enumerate(found, 1)],
                summary=f"{len(steps)} changes",
                steps=[s.text for s in steps],
            )
        )

    @staticmethod
    def _items(chat: Chat, waiting: Waiting) -> ChatItems:
        """Everything read so far, this round's reads included."""
        this_round = [{"role": "tool", "tool_call_id": k, "content": v} for k, v in waiting.results.items()]
        return ChatItems.from_messages(chat.messages + this_round, base=ChatItems.load(chat.facts))

    @staticmethod
    def _said(chat: Chat) -> str:
        return " ".join(str(m.get("content") or "") for m in chat.messages if m.get("role") == "user")

    @classmethod
    def _refs(cls, chat: Chat, waiting: Waiting, args: dict[str, Any]) -> list[Ref]:
        """The write's ids against everything read so far, this round's reads included."""
        return check(args, cls._items(chat, waiting), cls._said(chat))

    def _nudge(self, chat: Chat) -> str | None:
        """A note for a model that stops in text where it should plan; at most one per request.

        Two cases: a plan was blocked (missing item) and none reached the user; or the model
        loaded actions that change data but never planned or wrote anything."""
        start = max((i for i, m in enumerate(chat.messages) if m.get("role") == "user"), default=0)
        turn = chat.messages[start:]
        if any(m.get("role") == "system" and m.get("content") in (NUDGE, NUDGE_NO_PLAN) for m in turn):
            return None
        calls = [c["function"] for m in turn for c in (m.get("tool_calls") or [])]
        results = [str(m.get("content")) for m in turn if m.get("role") == "tool"]
        if any('"outcome": "approved"' in r for r in results):
            return None  # a plan went through: the model may finish in text
        if any('"plan not shown to the user' in r for r in results):
            return NUDGE
        loaded: list[str] = []
        for function in calls:
            if function["name"] == "use_actions":
                loaded += json.loads(function.get("arguments") or "{}").get("action_ids", [])

        def changes_data(name: str) -> bool:  # an action id (loaded) or a tool name (called)
            action = self.by_id.get(name) or self.by_tool.get(name)
            return action is not None and action.effect != "read"

        wrote = any(c["name"] == "plan_writes" or changes_data(c["name"]) for c in calls)
        changes = any(changes_data(i) for i in loaded)
        return NUDGE_NO_PLAN if changes and not wrote else None

    async def _resolve(self, chat: Chat, approve: bool, reason: str) -> None:
        waiting = chat.waiting
        assert waiting is not None
        for item in waiting.pending:
            if item.action_id == "plan_writes":
                chat.plan_approved = approve
                chat.plan_actions = [str(a) for a in item.inputs.get("actions", [])] if approve else []
                chat.steps.append(
                    Step(
                        kind="plan" if approve else "declined",
                        action_id="plan_writes",
                        text=" / ".join(item.steps) if approve else reason,
                    )
                )
                message = "approved: run these writes now, no need to ask again" if approve else f"{reason}: not run"
                outcome = "approved" if approve else "declined"
                waiting.results[item.call_id] = _json({"outcome": outcome, "message": message})
            elif approve:
                waiting.results[item.call_id] = await self._run_action(
                    chat, self.by_id[item.action_id], item.inputs, confirmed=True, refs=item.refs
                )
            else:
                chat.steps.append(Step(kind="declined", action_id=item.action_id, text=reason))
                waiting.results[item.call_id] = _json({"outcome": "declined", "message": f"{reason}: not run"})
        self._answer(chat, waiting)
        chat.waiting = None

    @staticmethod
    def _answer(chat: Chat, waiting: Waiting) -> None:
        for call_id in waiting.order:
            chat.messages.append({"role": "tool", "tool_call_id": call_id, "content": waiting.results[call_id]})

    # -- loop -------------------------------------------------------------------------

    async def _loop(self, chat: Chat) -> None:
        for _ in range(self.max_rounds):
            try:
                message = await asyncio.to_thread(self.llm.chat, chat.messages, self._tools(chat))
            except LLMError as exc:
                chat.steps.append(Step(kind="error", text=str(exc)))
                return
            chat.usage.add(message.pop("usage", None))  # kept out of the messages sent back
            chat.messages.append(message)
            calls = message.get("tool_calls") or []
            if not calls and (note := self._nudge(chat)):
                chat.messages.append({"role": "system", "content": note})  # once per request
                continue
            if message.get("content"):
                chat.steps.append(Step(kind="assistant", text=message["content"]))
            if not calls:
                return
            waiting = Waiting(order=[c["id"] for c in calls])
            for call in calls:
                await self._call(chat, call, waiting)
            if waiting.pending:
                chat.waiting = waiting  # the reads already ran; the writes wait for the user
                return
            self._answer(chat, waiting)
        chat.steps.append(Step(kind="error", text=f"stopped after {self.max_rounds} steps: ask again to go on"))


NUDGE = (
    "App note: your plan was blocked because an item it needs does not exist (or is not the one the user "
    "named), and you answered in text. Do not ask the user: search for the action that creates the missing "
    "item and call plan_writes again with that step first; approving the plan is the user's yes. Answer in "
    "text only if no action in the catalog can create it, and then say which one is missing."
)
NUDGE_NO_PLAN = (
    "App note: you loaded actions that change data but answered in text without a plan. If the request "
    "needs changes, do not ask the user whether to go on: call plan_writes (create missing items first); "
    "approving the plan is the user's yes. Answer in text only if the request needs no change, or if no "
    "action in the catalog can do it (then say which part is not possible)."
)


class ChatRepository:
    def __init__(self, db: AsyncDatabase):
        self.items = db[CHATS]

    async def ensure_indexes(self) -> None:
        await self.items.create_index("id", unique=True)

    async def save(self, chat: Chat) -> None:
        await self.items.replace_one({"id": chat.id}, chat.model_dump(), upsert=True)

    async def get(self, chat_id: str) -> Chat | None:
        doc = await self.items.find_one({"id": chat_id}, {"_id": 0})
        return Chat.model_validate(doc) if doc else None


class ChatBusy(RuntimeError):
    pass


class ChatService:
    """Chats for the API: load the catalog, run the agent, save the chat."""

    def __init__(self, catalog: CatalogRepository, replays: ReplayService, chats: ChatRepository):
        self.catalog = catalog
        self.replays = replays
        self.chats = chats
        self._busy: set[str] = set()

    async def start(self, product: str, llm: ChatLLM) -> ChatView:
        _, actions = await self.catalog.load_all(product)  # NotFound when there is no catalog
        chat = new_chat(product, actions, llm.name)
        await self.chats.save(chat)
        return view(chat)

    async def get(self, chat_id: str) -> Chat:
        chat = await self.chats.get(chat_id)
        if chat is None:
            raise NotFound(f"no chat {chat_id}")
        return chat

    async def _agent(self, chat: Chat, llm: ChatLLM) -> Agent:
        _, actions = await self.catalog.load_all(chat.product)

        async def run(action_id: str, inputs: dict[str, Any], confirmed: bool) -> tuple[ReplayRecord, Result]:
            request = AgentRequest(inputs=inputs, confirm=confirmed, chat=chat.id)
            return await self.replays.run_full(chat.product, action_id, request)

        return Agent(llm, actions, run)

    async def _turn(self, chat_id: str, llm: ChatLLM, work: Callable[[Agent, Chat], Awaitable[None]]) -> ChatView:
        if chat_id in self._busy:
            raise ChatBusy("the agent is still working on this chat")
        self._busy.add(chat_id)
        try:
            chat = await self.get(chat_id)
            await work(await self._agent(chat, llm), chat)
            await self.chats.save(chat)
            return view(chat)
        finally:
            self._busy.discard(chat_id)

    async def send(self, chat_id: str, text: str, llm: ChatLLM) -> ChatView:
        return await self._turn(chat_id, llm, lambda agent, chat: agent.send(chat, text))

    async def confirm(self, chat_id: str, approve: bool, llm: ChatLLM) -> ChatView:
        return await self._turn(chat_id, llm, lambda agent, chat: agent.confirm(chat, approve))
