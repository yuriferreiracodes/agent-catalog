"""Id checks before a write: the agent must not send an item the user did not ask for.

The real case: the account had only "Sua primeira lista" (id 2). The user asked for the
"Newsletter" list. The model sent `listIds: [2]` and said "added to Newsletter".
"""

import json

import httpx
import pytest

from agentcatalog.agent.chat import NUDGE, NUDGE_NO_PLAN, new_chat
from agentcatalog.agent.grounding import (
    ChatItems,
    check,
    check_plan,
    created_kind,
    plan_steps,
    problems,
    references,
    summarize,
    unseen,
    user_named,
)
from agentcatalog.catalog.model import Parameter, RequestBody

from .factories import action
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


# -- reads ------------------------------------------------------------------------------


def test_a_read_with_an_invented_path_id_is_caught():
    """The real case: `{pid}` is an id, though `ID_FIELD` does not match it."""
    found = unseen({"path": {"pid": "dummy"}, "query": {"balanceDefinitionId": "dummy"}}, items(), "my points?")
    assert len(found) == 2 and "pid dummy was not read in this chat" in found[0]


def test_a_read_with_ids_from_the_chat_or_the_user_passes():
    seen = items(read("a", {"programs": [{"pid": 41, "name": "Gold"}], "templates": [{"id": "t-9"}]}))
    assert unseen({"path": {"pid": 41}, "query": {"templateId": "T-9"}}, seen, "") == []
    assert unseen({"path": {"uuid": "ab12"}}, items(), "show feed ab12") == []


def test_a_path_value_that_is_not_an_id_is_free():
    """A step type or an email in the path is not an item id: it is not checked."""
    assert unseen({"path": {"type": "time_delay", "email": "e@example.com"}}, items(), "") == []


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


STEP = {"action_id": "contacts_create", "text": "Create eduardo@example.com in Newsletter", "needs": ["Newsletter"]}


def plan_script(*after):
    return [
        say(call("use_actions", {"action_ids": ["contacts_create", "contacts_get_lists"]})),
        say(call("contacts_get_lists", {})),
        say(call("plan_writes", {"steps": [STEP]}, "p1")),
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
    assert plan.action_id == "plan_writes" and plan.steps == ["Create eduardo@example.com in Newsletter"]
    assert writes(product) == []  # nothing runs before the plan is approved
    await bot.confirm(chat, approve=True)
    assert chat.waiting is None and len(writes(product)) == 1  # the write ran without a second click
    assert [s.kind for s in chat.steps if s.kind in ("plan", "action")] == ["action", "plan", "action"]


@pytest.mark.anyio
async def test_an_approved_plan_still_stops_a_wrong_id():
    product = Newsletter()
    other = {"body": {"email": "eduardo@example.com", "listIds": [99]}}
    llm = ScriptedLLM(*plan_script(say(call("contacts_create", other, "w1")), say(text="Wrong list.")))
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


# -- the plan is checked before the user sees it ----------------------------------------------

EFFECTS = {"contacts_create_list": "write", "contacts_create": "write", "contacts_add_to_list": "write"}


def plan(*steps):
    return plan_steps(list(steps))


def test_the_real_plan_is_caught_a_step_uses_a_list_that_does_not_exist():
    """The real run: lists read ("Sua primeira lista" only), then a plan that adds Eduardo to Newsletter."""
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    bad = plan(
        {"action_id": "contacts_create", "text": "Create Eduardo", "creates": "eduardo@example.com"},
        {
            "action_id": "contacts_add_to_list",
            "text": "Add him to Newsletter",
            "needs": ["eduardo@example.com", "Newsletter"],
        },
    )
    found = check_plan(bad, seen, EFFECTS)
    assert len(found) == 1 and "step 2 needs 'Newsletter'" in found[0] and "add that step before" in found[0]


def test_a_plan_that_creates_the_missing_list_first_passes():
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    good = plan(
        {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
        {"action_id": "contacts_create", "text": "Create Eduardo in it", "needs": ["newsletter"]},
    )
    assert check_plan(good, seen, EFFECTS) == []


def test_the_order_matters():
    backwards = plan(
        {"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]},
        {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
    )
    assert "step 1 needs 'Newsletter'" in check_plan(backwards, items(), EFFECTS)[0]


def test_any_text_a_result_showed_counts_as_existing():
    """An attribute has no id; a contact is known by its email: both were read, so both exist."""
    seen = items(
        read("a", {"attributes": [{"name": "NOME", "category": "normal"}]}),
        read("b", {"contacts": [{"id": 4, "email": "eduardo@example.com"}]}),
    )
    step = {"action_id": "contacts_create", "text": "Set NOME", "needs": ["nome", "Eduardo@Example.com"]}
    assert check_plan(plan(step), seen, EFFECTS) == []


def test_a_step_needs_a_real_catalog_action():
    found = check_plan(plan({"action_id": "send_fax", "text": "Fax it"}, "No action at all"), items(), EFFECTS)
    assert "send_fax is not in the catalog" in found[0] and "tell the user what is not possible" in found[0]
    assert "give the action_id" in found[1]


class Lists(FakeProduct):
    """Lists can be created; the new list gets id 9."""

    def api(self, request):
        path = request.url.path
        if request.headers.get("api-key") == KEY and path == "/v3/contacts/lists":
            if request.method == "POST":
                return httpx.Response(201, json={"id": 9})
            return httpx.Response(200, json={"lists": [{"id": 2, "name": "Sua primeira lista"}], "count": 1})
        return super().api(request)


def with_create_list():
    body = RequestBody(content={"application/json": {"type": "object", "properties": {"name": {"type": "string"}}}})
    return [*catalog(), action("contacts_create_list", "POST", "/contacts/lists", request_body=body)]


@pytest.mark.anyio
async def test_missing_list_end_to_end_one_plan_one_approval_create_first_then_use():
    product = Lists()
    actions = with_create_list()
    bad_plan = {
        "steps": [{"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]}]
    }
    good_plan = {
        "steps": [
            {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
            {"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]},
        ]
    }
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_get_lists", "contacts_create_list", "contacts_create"]})),
        say(call("contacts_get_lists", {})),
        say(call("plan_writes", bad_plan, "p1")),  # sent back: Newsletter does not exist
        say(call("plan_writes", good_plan, "p2")),  # shown to the user
        say(call("contacts_create_list", {"body": {"name": "Newsletter"}}, "w1")),
        say(call("contacts_create", {"body": {"email": "eduardo@example.com", "listIds": [9]}}, "w2")),
        say(text="Created the list Newsletter and Eduardo in it."),
    )
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, ASK)

    assert [s.kind for s in chat.steps].count("blocked") == 1
    assert chat.waiting.pending[0].steps == ["Create the list Newsletter", "Create Eduardo in Newsletter"]
    await bot.confirm(chat, approve=True)  # one click for both writes
    assert [(r.method, r.url.path) for r in writes(product)] == [
        ("POST", "/v3/contacts/lists"),
        ("POST", "/v3/contacts"),
    ]
    assert chat.waiting is None


@pytest.mark.anyio
async def test_a_write_outside_the_plan_asks_again():
    product = Newsletter()
    actions = with_create_list()
    llm = ScriptedLLM(
        *plan_script(say(call("contacts_create_list", {"body": {"name": "Extra"}}, "w1"))),
    )
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, ASK)
    await bot.confirm(chat, approve=True)
    assert chat.waiting.pending[0].action_id == "contacts_create_list" and writes(product) == []


@pytest.mark.anyio
async def test_each_step_of_the_plan_runs_once():
    """The plan said one contact: a second create of the same kind is not what the user approved."""
    product = Newsletter()
    second = {"body": {"email": "other@example.com", "listIds": [7]}}
    llm = ScriptedLLM(
        *plan_script(say(call("contacts_create", RIGHT, "w1")), say(call("contacts_create", second, "w2"))),
    )
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)
    await bot.confirm(chat, approve=True)
    assert len(writes(product)) == 1 and chat.plan_actions == []
    assert chat.waiting.pending[0].call_id == "w2"  # the extra write waits for the user


@pytest.mark.anyio
async def test_a_failed_step_stops_the_plan():
    product = Newsletter()
    bad_email = {"body": {"email": "not-an-email", "listIds": [7]}}
    llm = ScriptedLLM(
        *plan_script(say(call("contacts_create", bad_email, "w1")), say(call("contacts_create", RIGHT, "w2"))),
    )
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, ASK)
    await bot.confirm(chat, approve=True)
    assert not chat.plan_approved
    assert chat.waiting.pending[0].call_id == "w2"  # the next write waits for the user


def test_a_plan_may_not_swap_the_named_list_for_another_one():
    """Live, after the first block: the model planned to use "Sua primeira lista" instead of Newsletter."""
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    swap = plan({"action_id": "contacts_create", "text": "Add to Sua primeira lista", "needs": ["Sua primeira lista"]})
    found = check_plan(swap, seen, EFFECTS, ASK)
    assert "uses the list 'Sua primeira lista', but the user asked for another list" in found[0]


def test_an_item_of_a_kind_the_user_did_not_mention_is_fine_in_a_plan():
    """Creating Newsletter needs a folder; the user said nothing about folders."""
    seen = items(read("a", {"folders": [{"id": 1, "name": "Your first folder"}]}))
    step = {"action_id": "contacts_create_list", "text": "Create Newsletter", "needs": ["Your first folder"]}
    assert check_plan(plan(step), seen, EFFECTS, ASK) == []
    ask = "Create a list called VIP Customers in the Partners folder."
    assert "uses the folder 'Your first folder'" in check_plan(plan(step), seen, EFFECTS, ask)[0]


@pytest.mark.anyio
async def test_giving_up_after_a_blocked_plan_gets_one_nudge():
    """Live: after a blocked plan, the model sometimes asks in text instead of adding the create step."""
    product = Lists()
    actions = with_create_list()
    bad_plan = {
        "steps": [{"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]}]
    }
    good_plan = {
        "steps": [
            {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
            {"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]},
        ]
    }
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_get_lists", "contacts_create_list", "contacts_create"]})),
        say(call("contacts_get_lists", {})),
        say(call("plan_writes", bad_plan, "p1")),
        say(text="There is no Newsletter list. Do you want me to create it?"),  # gives up
        say(call("plan_writes", good_plan, "p2")),  # after the nudge
    )
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, ASK)
    assert chat.waiting.pending[0].steps[0] == "Create the list Newsletter"
    assert not any(s.kind == "assistant" for s in chat.steps)  # the given-up text is not shown
    assert sum(m.get("content") == NUDGE for m in chat.messages) == 1


@pytest.mark.anyio
async def test_only_one_nudge_then_the_answer_goes_to_the_user():
    product = Lists()
    actions = with_create_list()
    bad_plan = {
        "steps": [{"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]}]
    }
    llm = ScriptedLLM(
        say(call("contacts_get_lists", {})),
        say(call("plan_writes", bad_plan, "p1")),
        say(text="No list."),
        say(text="No action can create lists here."),
    )
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, ASK)
    assert [s.text for s in chat.steps if s.kind == "assistant"] == ["No action can create lists here."]


@pytest.mark.anyio
async def test_a_model_that_loads_writes_but_answers_without_a_plan_gets_one_nudge():
    """Live: the model read the lists and answered "there is no Newsletter list" without trying a plan."""
    product = Lists()
    actions = with_create_list()
    good_plan = {
        "steps": [
            {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
            {"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]},
        ]
    }
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_get_lists", "contacts_create_list", "contacts_create"]})),
        say(call("contacts_get_lists", {})),
        say(text="I can't: there is no Newsletter list."),
        say(call("plan_writes", good_plan, "p1")),
    )
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, ASK)
    assert chat.waiting.pending[0].action_id == "plan_writes"
    assert sum(m.get("content") == NUDGE_NO_PLAN for m in chat.messages) == 1


@pytest.mark.anyio
async def test_a_read_only_question_is_not_nudged():
    product = Lists()
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_get_lists"]})),
        say(call("contacts_get_lists", {})),
        say(text="You have 1 list: Sua primeira lista."),
    )
    bot = agent(llm, product)
    chat = new_chat("Acme", catalog(), llm.name)
    await bot.send(chat, "Which lists do I have?")
    assert [s.text for s in chat.steps if s.kind == "assistant"] == ["You have 1 list: Sua primeira lista."]
    assert not any(m.get("role") == "system" for m in chat.messages[1:])


@pytest.mark.anyio
async def test_the_same_bad_plan_twice_never_reaches_the_user():
    """Live: the model sent the same plan (no step that creates Newsletter) twice."""
    product = Lists()
    actions = with_create_list()
    bad_plan = {
        "steps": [{"action_id": "contacts_create", "text": "Create Eduardo in Newsletter", "needs": ["Newsletter"]}]
    }
    llm = ScriptedLLM(
        say(call("contacts_get_lists", {})),
        say(call("plan_writes", bad_plan, "p1")),
        say(call("plan_writes", bad_plan, "p2")),
        say(text="There is no Newsletter list."),  # gets the one nudge
        say(text="There is no Newsletter list and I cannot create one."),
    )
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, ASK)
    assert chat.waiting is None and writes(product) == []
    assert [s.kind for s in chat.steps].count("blocked") == 2
    assert [s.text for s in chat.steps if s.kind == "assistant"] == [
        "There is no Newsletter list and I cannot create one."
    ]
    assert "same plan again" in llm.last_tool_results(3)[-1]["message"]


def test_an_item_named_by_an_id_the_chat_read_exists():
    """Live: the model wrote the need as "folder 1" instead of the folder's name."""
    seen = items(read("a", {"folders": [{"id": 1, "name": "Your first folder"}]}))
    for need in ("folder 1", "#1", "1"):
        step = {"action_id": "contacts_create_list", "text": "Create Newsletter", "needs": [need]}
        assert check_plan(plan(step), seen, EFFECTS) == [], need
    step = {"action_id": "contacts_create_list", "text": "Create Newsletter", "needs": ["folder 5"]}
    assert "needs 'folder 5'" in check_plan(plan(step), seen, EFFECTS)[0]


def test_a_swapped_list_is_caught_from_the_step_text_too():
    """Live: the plan said "Add ... to list Sua primeira lista" but did not put that list in `needs`."""
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    step = {"action_id": "contacts_create", "text": "Add contact eduardo@example.com to list Sua primeira lista"}
    assert "uses the list 'sua primeira lista'" in check_plan(plan(step), seen, EFFECTS, ASK)[0]
    fine = {"action_id": "contacts_create_list", "text": "Create list Newsletter", "creates": "Newsletter"}
    assert check_plan(plan(fine), seen, EFFECTS, ASK) == []


# -- the whole request, and long results ----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "named"),
    [
        (ASK, [("list", "Newsletter")]),
        (
            "Create a list called VIP Customers in the Partners folder.",
            [("list", "VIP Customers"), ("folder", "Partners")],
        ),
        ('Create the VIP list in the "Partners" folder', [("list", "VIP"), ("folder", "Partners")]),
        ("Create list Newsletter", [("list", "Newsletter")]),
        ("add him to the newsletter list", []),  # lowercase: not checked
        ("List my folders", []),  # the first word of a sentence is not a name
    ],
)
def test_what_the_user_named(text, named):
    assert user_named(text, {"list", "folder"}) == named


def test_a_plan_that_drops_the_list_is_sent_back():
    """Live: after a block, the model sent a plan with only "Create the contact" and no Newsletter."""
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    shrunk = plan({"action_id": "contacts_create", "text": "Create the contact eduardo@example.com", "creates": "x"})
    found = check_plan(shrunk, seen, EFFECTS, ASK)
    assert found == [
        "the plan leaves out the list 'Newsletter' the user asked for. Cover the whole request: "
        "if the list does not exist, add a step that creates it first, then use it"
    ]
    whole = plan(
        {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
        {"action_id": "contacts_create", "text": "Create eduardo@example.com in Newsletter", "needs": ["Newsletter"]},
    )
    assert check_plan(whole, seen, EFFECTS, ASK) == []


def test_facts_come_from_the_full_result_not_the_cut_text():
    """Live: a long attributes answer was cut for the LLM (no longer JSON), so NOME looked unread."""
    attributes = {"attributes": [{"name": f"ATTR_{i}", "category": "normal", "type": "text"} for i in range(400)]}
    attributes["attributes"].append({"name": "NOME", "category": "normal", "type": "text"})
    cut = json.dumps({"outcome": "ok", "response": attributes})[:6000] + "... (cut)"
    assert "nome" not in ChatItems.from_messages([tool("a", {})]).values
    assert "nome" not in ChatItems.from_messages([{"role": "tool", "tool_call_id": "a", "content": cut}]).values
    facts = ChatItems()
    facts.add_result({"response": attributes}, {})
    kept = ChatItems.load(facts.dump())  # stored with the chat
    assert "nome" in ChatItems.from_messages([], base=kept).values


@pytest.mark.anyio
async def test_the_agent_keeps_facts_from_full_results():
    product = Lists()
    actions = with_create_list()
    llm = ScriptedLLM(say(call("contacts_get_lists", {})), say(text="One list."))
    bot = agent(llm, product, actions)
    chat = new_chat("Acme", actions, llm.name)
    await bot.send(chat, "Which lists do I have?")
    assert chat.facts["names"] == {"2": "Sua primeira lista"} and chat.facts["kinds"] == {"sua primeira lista": "list"}


# -- items the user did not ask for -----------------------------------------------------------

KINDS = {"contacts_create_folder": "folder", "contacts_create_list": "list", "contacts_create": "contact"}
EFFECTS_ALL = {**EFFECTS, "contacts_create_folder": "write"}
EXTRA_FOLDER = plan(
    {"action_id": "contacts_create_folder", "text": "Create the folder Newsletter", "creates": "Newsletter"},
    {"action_id": "contacts_create_list", "text": "Create the list Newsletter", "creates": "Newsletter"},
    {"action_id": "contacts_create", "text": "Create eduardo@example.com in Newsletter", "needs": ["Newsletter"]},
)


def test_created_kind_comes_from_the_path():
    assert created_kind("POST", "/contacts/folders") == "folder"
    assert created_kind("POST", "/contacts/lists") == "list"
    assert created_kind("POST", "/contacts") == "contact"
    assert created_kind("POST", "/crm/pipelines/{id}/stages") == "stage"
    assert created_kind("GET", "/contacts/folders") == ""


def test_an_extra_folder_without_reading_the_folders_is_sent_back():
    """Live: for "the Newsletter list" the plan also created a folder "Newsletter", without reading folders."""
    seen = items(read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}))
    found = check_plan(EXTRA_FOLDER, seen, EFFECTS_ALL, ASK, KINDS)
    assert found == [
        "step 1 creates a folder the user did not ask for. Read the existing folders first and use one; "
        "create a new folder only if there is none"
    ]


def test_an_extra_folder_when_folders_exist_is_sent_back_with_their_names():
    seen = items(
        read("a", {"lists": [{"id": 2, "name": "Sua primeira lista"}]}),
        read("b", {"folders": [{"id": 1, "name": "Your first folder"}], "count": 1}),
    )
    found = check_plan(EXTRA_FOLDER, seen, EFFECTS_ALL, ASK, KINDS)
    assert found == [
        "step 1 creates a folder the user did not ask for, but the account has some: use one (Your first folder)"
    ]


def test_an_extra_folder_is_fine_when_the_account_has_none():
    seen = items(read("a", {"lists": []}), read("b", {"folders": [], "count": 0}))
    assert check_plan(EXTRA_FOLDER, seen, EFFECTS_ALL, ASK, KINDS) == []


def test_items_the_user_asked_for_may_be_created():
    seen = items(read("b", {"folders": [{"id": 1, "name": "Your first folder"}]}))
    partners = plan(
        {"action_id": "contacts_create_folder", "text": "Create the folder Partners", "creates": "Partners"},
        {"action_id": "contacts_create_list", "text": "Create VIP Customers in Partners", "creates": "VIP Customers"},
    )
    ask = "Create a list called VIP Customers in the Partners folder."
    assert check_plan(partners, seen, EFFECTS_ALL, ask, KINDS) == []  # the user said "folder"
    ana = plan({"action_id": "contacts_create", "text": "Create ana@example.com", "creates": "ana@example.com"})
    # "contact" is not said, but the user named ana@example.com
    assert check_plan(ana, seen, EFFECTS_ALL, "Add Ana (ana@example.com) to the VIP group", KINDS) == []


def test_the_whole_request_is_checked_even_when_the_account_has_no_item_of_that_kind():
    """With no list at all, "list" is still a known kind (the lists answer was empty)."""
    shrunk = plan({"action_id": "contacts_create", "text": "Create eduardo@example.com", "creates": "x"})
    assert "leaves out the list 'Newsletter'" in check_plan(shrunk, items(read("a", {"lists": []})), EFFECTS, ASK)[0]


@pytest.mark.anyio
async def test_a_read_with_an_invented_id_is_never_sent():
    pid = Parameter(name="pid", location="path", required=True, schema={"type": "string"})
    programs = action("programs_get", "GET", "/programs/{pid}", parameters=[pid])
    product = FakeProduct()
    llm = ScriptedLLM(say(call("programs_get", {"path": {"pid": "dummy"}})), say(text="No program to read."))
    chat = new_chat("Acme", [programs], llm.name)
    await agent(llm, product, [programs]).send(chat, "How many points do my members have?")

    assert product.sent == []  # the product never saw the made-up id
    assert next(s for s in chat.steps if s.kind == "blocked").action_id == "programs_get"
    answer = llm.last_tool_results(1)[-1]
    assert answer["outcome"] == "blocked" and "never invent ids" in answer["problems"][0]
