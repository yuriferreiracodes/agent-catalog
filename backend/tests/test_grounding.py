"""Id checks before a write: the agent must not send an item the user did not ask for.

The real case: the account had only "Sua primeira lista" (id 2). The user asked for the
"Newsletter" list. The model sent `listIds: [2]` and said "added to Newsletter".
"""

import json

import httpx
import pytest

from agentcatalog.agent.chat import new_chat
from agentcatalog.agent.grounding import ChatItems, check, problems, references, summarize

from .test_agent import ScriptedLLM, agent, call, catalog, say
from .test_replay import KEY, FakeProduct

ASK = "Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list"
WRONG = {"body": {"email": "eduardo@example.com", "listIds": [2]}}


def tool(call_id, payload):
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(payload)}


def read(call_id, response):
    return tool(call_id, {"outcome": "ok", "response": response})


def items(*results):
    return ChatItems.from_messages(list(results))


# -- what the chat has seen --------------------------------------------------------------


def test_items_come_from_any_shape_of_answer():
    seen = items(
        read("a", {"lists": [{"id": 2, "name": "Sua primeira lista", "folderId": 1}], "count": 1}),
        read("b", {"folders": [{"id": 1, "name": "Your First Folder"}]}),
        read("c", {"data": {"items": [{"id": "tpl_9", "title": "Welcome"}]}}),
        read("d", {"segments": [{"id": 5, "label": "VIP"}, {"id": 6}]}),
    )
    assert seen.names == {"2": "Sua primeira lista", "1": "Your First Folder", "tpl_9": "Welcome", "5": "VIP"}
    assert {"1", "2", "5", "6", "tpl_9"} <= seen.seen


def test_an_item_the_agent_just_created_is_known_by_the_name_it_sent():
    messages = [
        say(call("contacts_create_list", {"body": {"name": "Newsletter", "folderId": 1}}, "w1")),
        tool("w1", {"outcome": "ok", "response": {"id": 7}}),
    ]
    seen = ChatItems.from_messages(messages)
    assert seen.names["7"] == "Newsletter" and "7" in seen.seen


def test_a_note_before_the_json_is_ignored():
    content = 'Same result below:\n{"response": {"id": 3, "name": "VIP"}}'
    note = {"role": "tool", "tool_call_id": "a", "content": content}
    assert ChatItems.from_messages([note]).names == {"3": "VIP"}


def test_references_are_id_fields_only():
    inputs = {
        "path": {"listId": 2, "identifier": "eduardo@example.com"},
        "query": {"limit": 10, "folder_id": "1"},
        "body": {"email": "x@example.com", "listIds": [2, 3], "templateId": 9, "name": "N", "id": 4},
    }
    assert references(inputs) == [
        ("listId", "2"),
        ("folder_id", "1"),
        ("listIds", "2"),
        ("listIds", "3"),
        ("templateId", "9"),
        ("id", "4"),
    ]


# -- the checks ---------------------------------------------------------------------------


def test_the_real_case_is_caught():
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    refs = check(WRONG, seen, ASK)
    assert refs[0].name == "Sua primeira lista"
    assert "is 'Sua primeira lista', but the user did not name it" in problems(refs)[0]


def test_the_list_the_user_named_passes_ignoring_case():
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}, {"id": 7, "name": "NEWSLETTER"}]}))
    refs = check({"body": {"email": "e@example.com", "listIds": [7]}}, seen, ASK)
    assert refs[0].name == "NEWSLETTER" and problems(refs) == []


def test_an_invented_id_is_caught():
    seen = items(read("a", {"lists": [{"id": 2, "name": "Newsletter"}]}))
    assert "was not read in this chat" in problems(check({"body": {"listIds": [99]}}, seen, ASK))[0]


def test_an_id_the_user_typed_is_not_invented():
    assert problems(check({"path": {"listId": 12}}, items(), "Add eduardo@example.com to list 12")) == []


def test_a_kind_of_item_the_user_did_not_mention_is_free():
    """The user said nothing about folders: any folder the agent read is fine (no warning)."""
    seen = items(read("a", {"folders": [{"id": 1, "name": "Your First Folder"}]}))
    refs = check({"body": {"name": "Newsletter", "folderId": 1}}, seen, "Create the Newsletter list")
    assert refs[0].name == "Your First Folder" and problems(refs) == []


@pytest.mark.parametrize(
    ("field", "items_key", "named", "other"),
    [
        ("folderId", "folders", "Clients", "Your First Folder"),
        ("templateId", "templates", "Welcome", "Black Friday"),
        ("segmentIds", "segments", "VIP", "Inactive"),
        ("pipeline_id", "pipelines", "Sales", "Hiring"),
    ],
)
def test_the_same_check_works_for_any_kind_of_item(field, items_key, named, other):
    """Nothing here knows about lists or about one product."""
    noun = items_key.removesuffix("s")
    ask = f"Use the {named} {noun} for this"
    seen = items(read("a", {items_key: [{"id": 1, "name": other}, {"id": 2, "name": named}]}))
    assert problems(check({"body": {field: 2}}, seen, ask)) == []
    assert f"is '{other}', but the user did not name it" in problems(check({"body": {field: 1}}, seen, ask))[0]


# -- in the agent -------------------------------------------------------------------------


class OneList(FakeProduct):
    def api(self, request):
        if request.url.path == "/v3/contacts/lists" and request.headers.get("api-key") == KEY:
            return httpx.Response(200, json={"lists": [{"id": 2, "name": "Sua primeira lista"}], "count": 1})
        return super().api(request)


def writes(product):
    return [r for r in product.sent if r.method != "GET"]


def script(*after):
    return [
        say(call("use_actions", {"action_ids": ["contacts_create", "contacts_get_lists"]})),
        say(call("contacts_get_lists", {})),
        say(call("contacts_create", WRONG, "w1")),
        *after,
    ]


@pytest.mark.anyio
async def test_the_agent_sends_a_wrong_list_back_to_the_model_not_to_the_user():
    product = OneList()
    llm = ScriptedLLM(*script(say(text="There is no Newsletter list. Shall I create it?")))
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)

    assert chat.waiting is None and writes(product) == []  # nothing to approve, nothing sent
    blocked = next(s for s in chat.steps if s.kind == "blocked")
    assert blocked.action_id == "contacts_create" and "Sua primeira lista" in blocked.text
    answer = llm.last_tool_results(3)[-1]
    assert answer["outcome"] == "blocked" and "did not name it" in answer["problems"][0]


@pytest.mark.anyio
async def test_the_same_call_again_goes_to_the_user_with_the_warning():
    product = OneList()
    again = say(call("contacts_create", WRONG, "w2"))
    llm = ScriptedLLM(*script(again, say(text="Created Eduardo in Sua primeira lista.")))
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)

    pending = chat.waiting.pending[0]
    assert pending.refs[0].name == "Sua primeira lista" and "did not name it" in pending.refs[0].warning
    await bot.confirm(chat, approve=True)
    assert len(writes(product)) == 1
    # the model is told which list it really used, by name
    used = llm.last_tool_results(4)[-1]["ids_used"]
    assert used == [{"field": "listIds", "id": "2", "name": "Sua primeira lista"}]


# -- the approval card and the plan ---------------------------------------------------------


def test_the_summary_says_what_will_run_with_names():
    seen = items(read("a", {"folders": [{"id": 1, "name": "Your first folder"}]}))
    inputs = {"body": {"name": "Newsletter", "folderId": 1}}
    line = summarize("Create a list", inputs, check(inputs, seen, "Create the Newsletter list"))
    assert line == "Create a list · name: Newsletter · folder: Your first folder (1)"


def plan_script(*after):
    return [
        say(call("use_actions", {"action_ids": ["contacts_create", "contacts_get_lists"]})),
        say(call("contacts_get_lists", {})),
        say(call("plan_writes", {"steps": ["Create the contact eduardo@example.com in Newsletter"]}, "p1")),
        *after,
    ]


class Newsletter(FakeProduct):
    def api(self, request):
        if request.url.path == "/v3/contacts/lists" and request.headers.get("api-key") == KEY:
            return httpx.Response(200, json={"lists": [{"id": 7, "name": "Newsletter"}], "count": 1})
        return super().api(request)


RIGHT = {"body": {"email": "eduardo@example.com", "listIds": [7]}}


@pytest.mark.anyio
async def test_one_approval_for_the_whole_plan():
    product = Newsletter()
    llm = ScriptedLLM(*plan_script(say(call("contacts_create", RIGHT, "w1")), say(text="Done.")))
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)

    plan = chat.waiting.pending[0]
    assert plan.action_id == "plan_writes" and plan.steps == ["Create the contact eduardo@example.com in Newsletter"]
    assert writes(product) == []  # nothing runs before the plan is approved
    await bot.confirm(chat, approve=True)
    assert chat.waiting is None and len(writes(product)) == 1  # the write ran without a second click
    assert [s.kind for s in chat.steps if s.kind in ("plan", "action")] == ["action", "plan", "action"]


@pytest.mark.anyio
async def test_an_approved_plan_still_stops_a_wrong_id():
    product = OneList()
    llm = ScriptedLLM(*plan_script(say(call("contacts_create", WRONG, "w1")), say(text="No Newsletter list.")))
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)
    await bot.confirm(chat, approve=True)
    assert writes(product) == [] and any(s.kind == "blocked" for s in chat.steps)


@pytest.mark.anyio
async def test_a_plan_covers_one_request_only():
    product = Newsletter()
    llm = ScriptedLLM(
        *plan_script(say(call("contacts_create", RIGHT, "w1")), say(text="Done.")),
        say(call("contacts_create", {"body": {"email": "ana@example.com", "listIds": [7]}}, "w2")),
    )
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)
    await bot.confirm(chat, approve=True)
    await bot.send(chat, "Also add Ana (ana@example.com) to the Newsletter list")
    assert chat.waiting.pending[0].action_id == "contacts_create"  # a new request asks again
    assert chat.waiting.pending[0].summary.startswith("contacts create · email: ana@example.com")


@pytest.mark.anyio
async def test_a_declined_plan_runs_nothing():
    product = Newsletter()
    llm = ScriptedLLM(*plan_script(say(text="OK, I did not change anything.")))
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)
    await bot.confirm(chat, approve=False)
    assert writes(product) == [] and not chat.plan_approved
    assert llm.last_tool_results(3)[-1]["outcome"] == "declined"
