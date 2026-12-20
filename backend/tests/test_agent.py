"""The chat agent with a scripted LLM and a fake product: search, load, read, ask, run, check."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from agentcatalog.agent.chat import Agent, new_chat, view
from agentcatalog.agent.tools import MAX_SCHEMA_CHARS, action_tool, search
from agentcatalog.api.app import create_app
from agentcatalog.api.deps import get_chat_llm
from agentcatalog.catalog.model import Action, RequestBody
from agentcatalog.llm import LLMError, OpenAIClient
from agentcatalog.replay.service import AgentRequest, execute_full

from .factories import action, contact_actions, meta
from .test_replay import KEY, FakeProduct, executor

EDUARDO = {"body": {"email": "eduardo@example.com", "attributes": {"FIRSTNAME": "Eduardo"}, "listIds": [2]}}


class Product(FakeProduct):
    def api(self, request):
        if request.url.path == "/v3/contacts/lists" and request.headers.get("api-key") == KEY:
            return httpx.Response(200, json={"lists": [{"id": 2, "name": "Newsletter"}, {"id": 3, "name": "VIP"}]})
        return super().api(request)


def catalog() -> list[Action]:
    create, get, delete = contact_actions()
    create.request_body.content["application/json"]["properties"]["attributes"] = {"type": "object"}
    lists = action("contacts_get_lists", "GET", "/contacts/lists", description="Get all the lists of contacts")
    big = action(
        "segments_create",
        request_body=RequestBody(content={"application/json": {"type": "object", "description": "x" * 20_000}}),
    )
    return [create, get, delete, lists, big]


def call(name, args, call_id=None):
    return {
        "id": call_id or f"call_{name}",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)},
    }


def say(*calls, text=None):
    return (
        {"role": "assistant", "content": text, "tool_calls": list(calls)}
        if calls
        else {"role": "assistant", "content": text}
    )


class ScriptedLLM:
    """Answers from a list; keeps what it saw, to check the tools and the tool results."""

    name = "scripted"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.seen: list[tuple[list, list]] = []

    def chat(self, messages, tools):
        self.seen.append((json.loads(json.dumps(messages)), tools))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def tool_names(self, index):
        return [t["function"]["name"] for t in self.seen[index][1]]

    def last_tool_results(self, index):
        return [json.loads(m["content"].split("... (cut")[0]) for m in self.seen[index][0] if m["role"] == "tool"]


def eduardo_script(final="Done: Eduardo is in Newsletter. Checked by reading the contact back."):
    return [
        say(
            call("search_actions", {"query": "create contact"}, "c1"), call("search_actions", {"query": "lists"}, "c2")
        ),
        say(call("use_actions", {"action_ids": ["contacts_create", "contacts_get_lists"]})),
        say(call("contacts_get_lists", {})),
        say(call("contacts_create", EDUARDO), text="I will create the contact."),
        say(text=final),
    ]


@pytest.fixture
def product():
    return Product()


def agent(llm, product, actions=None, **kwargs):
    actions = actions or catalog()
    by_id = {a.id: a for a in actions}
    records = []

    async def run(action_id, inputs, confirmed):
        request = AgentRequest(inputs=inputs, confirm=confirmed, chat="c0ffee00chat1234")
        found = execute_full("acme", 1, by_id[action_id], actions, executor(product), request, sleep=lambda s: None)
        records.append(found[0])
        return found

    built = Agent(llm, actions, run, **kwargs)
    built.records = records
    return built


@pytest.mark.anyio
async def test_fresh_agent_finds_actions_asks_before_writing_runs_and_checks(product):
    llm = ScriptedLLM(*eduardo_script())
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    assert [m["role"] for m in chat.messages] == ["system"]  # fresh: nothing from discovery
    await bot.send(chat, "Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list")

    # only the meta tools at first; the loaded actions became tools afterwards
    meta_tools = ["search_actions", "use_actions", "plan_writes"]
    assert llm.tool_names(0) == meta_tools
    assert llm.tool_names(2) == [*meta_tools, "contacts_create", "contacts_get_lists"]
    create_tool = llm.seen[2][1][3]["function"]
    assert create_tool["parameters"]["properties"]["body"]["required"] == ["email"]
    assert "approves" in create_tool["description"]
    found = llm.last_tool_results(1)
    assert found[0]["actions"][0]["id"] == "contacts_create" and found[1]["actions"][0]["id"] == "contacts_get_lists"
    # the read ran at once and the LLM got the real list ids
    assert llm.last_tool_results(3)[-1]["response"]["lists"][0] == {"id": 2, "name": "Newsletter"}

    # the write waits for the user: nothing was sent yet
    assert [p.action_id for p in view(chat).pending] == ["contacts_create"]
    assert view(chat).pending[0].inputs == EDUARDO
    assert not [r for r in product.sent if r.method == "POST"]

    await bot.confirm(chat, approve=True)
    assert product.contacts["1"]["email"] == "eduardo@example.com"
    result = llm.last_tool_results(4)[-1]
    assert result["result"] == "passed" and result["check"].startswith("passed: checked with contacts_get")
    assert view(chat).pending == [] and chat.steps[-1].text.startswith("Done: Eduardo")
    kinds = [s.kind for s in chat.steps]
    assert kinds == ["user", "search", "search", "load", "action", "assistant", "action", "assistant"]
    write = chat.steps[6]
    assert write.action_id == "contacts_create" and write.status == "passed" and write.replay_id
    assert all(r.by_fresh_agent for r in bot.records)


@pytest.mark.anyio
async def test_declined_or_ignored_writes_never_run(product):
    script = eduardo_script(final="OK, I did not create it.")
    llm = ScriptedLLM(*script)
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, "Create Eduardo")
    await bot.confirm(chat, approve=False)
    assert product.contacts == {} and chat.steps[-2].kind == "declined"
    assert llm.last_tool_results(4)[-1]["outcome"] == "declined"

    llm2 = ScriptedLLM(*eduardo_script()[:4], say(text="Sure, what next?"))
    bot2 = agent(llm2, product)
    chat2 = new_chat("Acme", catalog(), llm2.name)
    await bot2.send(chat2, "Create Eduardo")
    await bot2.send(chat2, "wait, no")  # a new message instead of approving
    assert product.contacts == {} and "new message" in llm2.last_tool_results(4)[-1]["message"]
    roles = [m["role"] for m in llm2.seen[4][0]]
    assert roles[-2:] == ["tool", "user"]  # every tool call is answered before the next user message
    with pytest.raises(ValueError):
        await bot2.confirm(chat2, approve=True)


@pytest.mark.anyio
async def test_bad_calls_are_answered_and_the_loop_is_bounded(product):
    llm = ScriptedLLM(
        say(
            {"id": "x1", "type": "function", "function": {"name": "search_actions", "arguments": "{not json"}},
            call("delete_everything", {}),
            call("use_actions", {"action_ids": ["nope"]}),
        ),
        *[say(call("search_actions", {"query": "contact"}, f"s{i}")) for i in range(3)],
    )
    chat = new_chat("Acme", catalog(), llm.name)
    await agent(llm, product, max_rounds=3).send(chat, "hi")
    results = llm.last_tool_results(1)
    assert "bad arguments" in results[0]["error"] and "unknown tool" in results[1]["error"]
    assert results[2]["unknown_ids"] == ["nope"]
    assert chat.steps[-1].kind == "error" and "stopped after 3 steps" in chat.steps[-1].text

    looping = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_get_lists"]})),
        *[say(call("contacts_get_lists", {}, f"l{i}")) for i in range(3)],
        say(text="done"),
    )
    chat = new_chat("Acme", catalog(), looping.name)
    await agent(looping, product).send(chat, "lists?")
    assert len([r for r in product.sent if r.url.path == "/v3/contacts/lists"]) == 1  # sent once
    assert looping.seen[3][0][-1]["content"].startswith("You already ran this read")

    failing = ScriptedLLM(LLMError("LLM answered HTTP 429"))
    chat = new_chat("Acme", catalog(), failing.name)
    await agent(failing, product).send(chat, "hi")
    assert chat.steps[-1].kind == "error" and "429" in chat.steps[-1].text


def test_search_and_tools():
    actions = catalog()
    assert search(actions, "create a contact")[0]["id"] == "contacts_create"
    assert search(actions, "Lists")[0]["id"] == "contacts_get_lists"
    assert search(actions, "zebra") == []
    assert search(actions, "contact", visibility="private") == []
    tool = action_tool(next(a for a in actions if a.id == "segments_create"))
    assert len(json.dumps(tool["function"]["parameters"])) < MAX_SCHEMA_CHARS
    assert tool["function"]["parameters"]["properties"]["body"]["type"] == "object"


@pytest.mark.parametrize("visibility", [None, "any", "both", "public"])
def test_search_filter_never_hides_public_writes(visibility):
    """A model sent visibility='both' meaning 'everything' and lost every public write (create contact, create list)."""
    found = [a["id"] for a in search(catalog(), "create contact", visibility)]
    assert "contacts_create" in found


def test_search_filter_includes_both_on_each_route():
    actions = [
        action("contacts_create"),
        action("contacts_get_lists", "GET", "/contacts/lists", visibility="both"),
        action("account_permissions", "GET", "/account/permissions", visibility="private", name="contacts permissions"),
    ]

    def by(visibility):
        return sorted(a["id"] for a in search(actions, "contacts", visibility))

    assert by("public") == ["contacts_create", "contacts_get_lists"]
    assert by("private") == ["account_permissions", "contacts_get_lists"]
    assert by(None) == by("any") == ["account_permissions", "contacts_create", "contacts_get_lists"]


REASONING = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "opaque"}


def responses_api(seen):
    """A fake Responses API: records the request, answers with reasoning + a tool call (or an error)."""

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = body = json.loads(request.content)
        if body["input"][-1].get("content") == "fail":
            return httpx.Response(400, json={"error": {"message": "Invalid schema for function 'x'"}})
        output = [
            REASONING,
            {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "search_actions", "arguments": "{}"},
            {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Looking."}]},
        ]
        return httpx.Response(200, json={"output": output, "usage": {"input_tokens": 12, "output_tokens": 3}})

    return handler


def test_openai_chat_uses_the_responses_api_with_reasoning():
    seen = {}
    llm = OpenAIClient("sk-test", "model-x", httpx.Client(transport=httpx.MockTransport(responses_api(seen))), "medium")
    tool = {"type": "function", "function": {"name": "t", "description": "d", "parameters": {"type": "object"}}}
    answer = llm.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}], [tool])

    assert seen["url"] == "https://api.openai.com/v1/responses"
    body = seen["body"]
    assert body["reasoning"] == {"effort": "medium"} and "temperature" not in body  # not allowed together
    assert body["store"] is False and body["include"] == ["reasoning.encrypted_content"]
    # flat tool; strict off, because catalog schemas do not follow the strict rules
    assert body["tools"] == [
        {"type": "function", "name": "t", "description": "d", "parameters": {"type": "object"}, "strict": False}
    ]
    assert body["input"] == [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]
    # the answer comes back in the Chat Completions shape the agent uses, with the reasoning to send back
    assert answer == {
        "role": "assistant",
        "content": "Looking.",
        "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "search_actions", "arguments": "{}"}}],
        "reasoning": [REASONING],
        "usage": {"input_tokens": 12, "output_tokens": 3},  # the agent adds it to the chat's cost
    }
    with pytest.raises(LLMError, match="HTTP 400 Invalid schema"):
        llm.chat([{"role": "user", "content": "fail"}], [])


def test_openai_chat_sends_back_reasoning_tool_calls_and_results_in_order():
    seen = {}
    llm = OpenAIClient("sk-test", "m", httpx.Client(transport=httpx.MockTransport(responses_api(seen))), "high")
    messages = [
        {"role": "user", "content": "add Eduardo"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [call("contacts_get_lists", {}, "c1")],
            "reasoning": [REASONING],
        },
        {"role": "tool", "tool_call_id": "c1", "content": '{"lists": []}'},
        {"role": "system", "content": "note"},
    ]
    llm.chat(messages, [])
    assert seen["body"]["input"] == [
        {"role": "user", "content": "add Eduardo"},
        REASONING,
        {"type": "function_call", "call_id": "c1", "name": "contacts_get_lists", "arguments": "{}"},
        {"type": "function_call_output", "call_id": "c1", "output": '{"lists": []}'},
        {"role": "system", "content": "note"},
    ]
    assert "tools" not in seen["body"]


@pytest.mark.parametrize(
    ("effort", "reasoning"),
    [("", None), ("none", {"effort": "none"})],
)
def test_openai_chat_without_reasoning_keeps_temperature_zero(effort, reasoning):
    seen = {}
    llm = OpenAIClient("sk-test", "m", httpx.Client(transport=httpx.MockTransport(responses_api(seen))), effort)
    llm.chat([{"role": "user", "content": "hi"}], [])
    assert seen["body"]["temperature"] == 0 and "include" not in seen["body"]
    assert seen["body"].get("reasoning") == reasoning


def test_structured_calls_never_use_reasoning():
    seen = {}

    def openai(request):
        seen["url"], seen["body"] = str(request.url), json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    llm = OpenAIClient("sk-test", "m", httpx.Client(transport=httpx.MockTransport(openai)), "high")
    llm.structured("s", "u", {"type": "object"}, "x")
    assert seen["url"].endswith("/v1/chat/completions")
    assert seen["body"]["temperature"] == 0 and "reasoning" not in seen["body"]


def test_chat_llm_reads_the_reasoning_setting(monkeypatch):
    from agentcatalog import llm as llm_module
    from agentcatalog.settings import Settings

    monkeypatch.setattr(llm_module, "get_settings", lambda: Settings(openai_api_key="sk-test", _env_file=None))
    assert llm_module.default_chat_llm().reasoning_effort == "medium"
    monkeypatch.setattr(
        llm_module,
        "get_settings",
        lambda: Settings(openai_api_key="sk-test", llm_reasoning_effort="", _env_file=None),
    )
    assert llm_module.default_chat_llm().reasoning_effort == ""


def test_chat_and_discovery_use_their_own_model(monkeypatch):
    """A small model is fine for the chat but drops most private actions in discovery (model check)."""
    from agentcatalog import llm as llm_module
    from agentcatalog.settings import Settings

    monkeypatch.setattr(llm_module, "get_settings", lambda: Settings(openai_api_key="sk-test", _env_file=None))
    assert llm_module.default_chat_llm().model == "gpt-5.4-nano"
    assert llm_module.default_llm().model == "gpt-5.4"

    settings = Settings(openai_api_key="sk-test", llm_model="chat-x", llm_discovery_model="disc-y", _env_file=None)
    monkeypatch.setattr(llm_module, "get_settings", lambda: settings)
    assert llm_module.default_chat_llm().model == "chat-x"
    assert llm_module.default_llm().model == "disc-y"
    # LLM_MODEL alone does not change discovery
    settings = Settings(openai_api_key="sk-test", llm_model="chat-x", _env_file=None)
    monkeypatch.setattr(llm_module, "get_settings", lambda: settings)
    assert llm_module.default_llm().model == "gpt-5.4"


def test_no_key_means_no_llm(monkeypatch):
    from agentcatalog import llm as llm_module
    from agentcatalog.settings import Settings

    monkeypatch.setattr(llm_module, "get_settings", lambda: Settings(openai_api_key="", _env_file=None))
    assert llm_module.default_llm() is None and llm_module.default_chat_llm() is None
    other = Settings(openai_api_key="sk-test", llm_provider="other", _env_file=None)
    monkeypatch.setattr(llm_module, "get_settings", lambda: other)
    assert llm_module.default_llm() is None and llm_module.default_chat_llm() is None


# -- API ------------------------------------------------------------------------------


@pytest.fixture
def client(mongo_settings, product):
    with TestClient(create_app(mongo_settings)) as c:
        c.app.state.replays.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(product))
        c.portal.call(c.app.state.catalog.save, meta(), catalog(), "manual")
        c.app.state.connections.vault.set_api_key("acme", "api-key", KEY)
        yield c


def test_chat_api(client, product):
    client.app.dependency_overrides[get_chat_llm] = lambda: None
    assert client.post("/api/chats", json={"product": "acme"}).status_code == 503

    llm = ScriptedLLM(*eduardo_script())
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    assert client.post("/api/chats", json={"product": "nope"}).status_code == 404
    started = client.post("/api/chats", json={"product": "acme"})
    assert started.status_code == 201
    chat_id = started.json()["id"]
    assert client.post(f"/api/chats/{chat_id}/confirm", json={"approve": True}).status_code == 409

    waiting = client.post(f"/api/chats/{chat_id}/messages", json={"text": "Create Eduardo, add to Newsletter"}).json()
    assert [p["action_id"] for p in waiting["pending"]] == ["contacts_create"]
    assert client.get(f"/api/chats/{chat_id}").json()["pending"] == waiting["pending"]  # saved in MongoDB

    done = client.post(f"/api/chats/{chat_id}/confirm", json={"approve": True}).json()
    assert done["pending"] == [] and done["steps"][-1]["text"].startswith("Done")
    replays = client.get("/api/replays/acme").json()
    assert {r["action_id"] for r in replays} == {"contacts_get_lists", "contacts_create"}
    assert all(r["by_fresh_agent"] and r["chat"] == chat_id[:12] for r in replays)  # the chat that ran it
    assert client.get("/api/chats/unknown").status_code == 404


@pytest.mark.anyio
async def test_an_action_with_a_long_id_can_be_called(product):
    """LLM function names are 64 characters at most: a longer id gets a short unique tool name."""
    from agentcatalog.agent.tools import tool_name

    long_id = "contacts_get_the_list_of_all_the_contact_lists_of_this_account_in_one_page"
    lists = next(a for a in catalog() if a.id == "contacts_get_lists").model_copy(update={"id": long_id})
    name = tool_name(long_id)
    assert len(name) == 64 and name != tool_name(long_id + "_other") and tool_name("short_id") == "short_id"
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": [long_id]})),
        say(call(name, {})),
        say(text="You have lists."),
    )
    actions = [*catalog(), lists]
    chat = new_chat("Acme", actions, llm.name)
    await agent(llm, product, actions).send(chat, "Which lists do I have?")
    assert name in llm.tool_names(1)
    action_steps = [s for s in chat.steps if s.kind == "action"]
    assert [(s.action_id, s.status) for s in action_steps] == [(long_id, "passed")]
