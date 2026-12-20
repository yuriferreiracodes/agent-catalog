"""Batch replay through the real app (TestClient), a scripted LLM and a fake product."""

import json

from agentcatalog import batch_replay, e2e
from agentcatalog.api.deps import get_chat_llm
from agentcatalog.verify.evidence_scan import scan_evidence

from .test_agent import ScriptedLLM, call, say
from .test_e2e import client, product  # noqa: F401 (fixtures)
from .test_replay import KEY

USAGE = {
    "input_tokens": 1000,
    "input_tokens_details": {"cached_tokens": 400},
    "output_tokens": 50,
    "output_tokens_details": {"reasoning_tokens": 30},
}


def with_usage(message):
    return {**message, "usage": USAGE}


def test_pick_reads_keeps_reads_in_a_stable_order():
    actions = [
        {"id": "b", "effect": "read", "visibility": "private"},
        {"id": "a", "effect": "read", "visibility": "public"},
        {"id": "c", "effect": "write", "visibility": "public"},
    ]
    assert [a["id"] for a in batch_replay.pick_reads(actions, None, 0, None)] == ["a", "b"]
    assert [a["id"] for a in batch_replay.pick_reads(actions, "private", 0, None)] == ["b"]
    assert [a["id"] for a in batch_replay.pick_reads(actions, None, 1, 1)] == ["b"]
    assert [a["id"] for a in batch_replay.pick_reads(actions, None, 0, None, ["b", "c"])] == ["b"]  # reads only


def _action(action_id, status, effect="read", visibility="public", fresh=True, note=""):
    from agentcatalog.catalog.model import Action, Replay

    return Action(
        id=action_id,
        name=action_id,
        visibility=visibility,
        effect=effect,
        method="GET",
        base_url="https://api.acme.test",
        path=f"/{action_id}",
        replay=Replay(status=status, by_fresh_agent=fresh and status != "not_run", note=note),
    )


def test_the_summary_takes_its_numbers_from_the_catalog(tmp_path):
    """The batch files only add the reason: the numbers are the catalog's, and old ids are left out."""

    def run(name, rows):
        results = [
            {"action_id": a, "visibility": "public", "status": st, "route": "", "message": m, "evidence": ""}
            for a, st, m in rows
        ]
        (tmp_path / f"{name}.json").write_text(json.dumps({"results": results, "usage": {"calls": 2}}))

    run("20260101T000000", [("a", "passed", ""), ("b", "not_run", "unknown tool"), ("old", "passed", "")])
    run("20260102T000000", [("b", "failed", "HTTP 403"), ("c", "not_run", "no deal id")])
    catalog = [
        _action("a", "passed"),
        _action("b", "passed", note="HTTP 200"),  # passed later, outside the batches (the chat)
        _action("c", "not_run"),
        _action("d", "not_run", effect="write"),  # never tried: counted, not listed
    ]
    text = batch_replay.write_summary(tmp_path, catalog).read_text()
    assert "| **all** | **2** | **0** | **0** | **2** | **4** |" in text
    assert "| read, public | 2 | 0 | 0 | 1 | 3 |" in text and "| write, public | 0 | 0 | 0 | 1 | 1 |" in text
    assert "| b | public | read | passed | yes | HTTP 200 |" in text  # the catalog wins over the batch
    assert "| c | public | read | not_run | no | no deal id |" in text  # the agent's reason is kept
    assert "| d |" not in text and "| old |" not in text and "Left out: 1 action(s)" in text
    assert "LLM use over all batch runs: 4 calls" in text


def test_a_fresh_agent_runs_the_reads_and_the_report_says_what_did_not_run(client, tmp_path):  # noqa: F811
    llm = ScriptedLLM(
        with_usage(say(call("use_actions", {"action_ids": ["contacts_get_lists", "web_permissions"]}))),
        with_usage(say(call("contacts_get_lists", {}, "c1"), call("web_permissions", {}, "c2"))),
        with_usage(
            say(text="Done.\n\ncontacts_get_lists - passed - HTTP 200\n`contacts_get` - not run - no contact id  ")
        ),
    )
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    report = batch_replay.run_batches("", "acme", batch_size=10, log=print, app=e2e.App("", client))

    results = {r.action_id: r for r in report.results}
    # the reads only (contacts_get_list: one list by id, the e2e catalog has it)
    assert set(results) == {"contacts_get", "contacts_get_list", "contacts_get_lists", "web_permissions"}
    assert results["contacts_get_lists"].status == "passed" and results["contacts_get_lists"].route == "public"
    assert results["web_permissions"].status == "passed" and results["web_permissions"].route == "private"
    assert results["contacts_get"].status == "not_run" and results["contacts_get"].message == "no contact id"
    assert "contacts_get" in llm.seen[0][0][-1]["content"]  # the agent got the whole list
    # tokens add up over the chat, and never go back to the model inside the messages
    assert report.usage["calls"] == 3 and report.usage["input_tokens"] == 3000
    assert report.usage["cached_input_tokens"] == 1200 and report.usage["reasoning_tokens"] == 90
    assert all("usage" not in m for m in llm.seen[-1][0])

    path = batch_replay.write_report(tmp_path / "replay-batch", report)
    text = path.read_text()
    assert "| web_permissions | private | passed | private |" in text and "3000 input tokens" in text
    assert KEY not in text and scan_evidence(tmp_path) == []


def test_chat_usage_adds_provider_answers():
    from agentcatalog.agent.chat import Usage

    usage = Usage()
    usage.add(USAGE)
    usage.add(None)  # an answer without usage is not a call to count
    usage.add({"input_tokens": 10, "output_tokens": 2})
    assert usage.model_dump() == {
        "calls": 2,
        "input_tokens": 1010,
        "cached_input_tokens": 400,
        "output_tokens": 52,
        "reasoning_tokens": 30,
    }


def test_a_write_scenario_creates_and_deletes_and_the_delete_is_checked(client, product, tmp_path):  # noqa: F811
    scenarios = tmp_path / "writes.json"
    scenarios.write_text(
        json.dumps(
            {"scenarios": [{"name": "contact", "request": "Create the contact {tag}@example.com, then delete it."}]}
        )
    )
    email = "replaytestx1@example.com"
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_create", "contacts_delete"]})),
        say(call("contacts_create", {"body": {"email": email}})),
        say(call("contacts_delete", {"path": {"identifier": email}})),
        say(text="Created and deleted."),
    )
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    report = batch_replay.run_scenarios("", "acme", scenarios, print, e2e.App("", client), tag="replaytest")

    assert email in llm.seen[0][0][-1]["content"]  # the tag went into the request
    assert {r.action_id: (r.effect, r.status) for r in report.results} == {
        "contacts_create": ("write", "passed"),
        "contacts_delete": ("delete", "passed"),
    }
    assert report.scenarios[0]["cleanup"] == "checked: gone (404)"
    assert product.contacts == {}  # nothing left in the product

    path = batch_replay.write_report(tmp_path / "replay-batch", report)
    assert "## Write scenarios" in path.read_text() and email not in path.read_text()
    catalog = [_action(r.action_id, r.status, effect=r.effect) for r in report.results]
    summary = batch_replay.write_summary(tmp_path / "replay-batch", catalog).read_text()
    assert "| write, public | 2 | 0 | 0 | 0 | 2 |" in summary


def test_sample_data_is_kept_and_a_cleanup_file_with_the_same_tag_deletes_it(client, product, tmp_path):  # noqa: F811
    """Sample data only creates (the reads need real ids); `{base}` is the same in both files."""
    keep = tmp_path / "sample.json"
    keep.write_text(json.dumps({"scenarios": [{"name": "c", "keep": True, "request": "Create {base}@example.com."}]}))
    clean = tmp_path / "cleanup.json"
    clean.write_text(json.dumps({"scenarios": [{"name": "c", "request": "Delete the contact {base}@example.com."}]}))
    email = "sample1@example.com"
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_create"]})),
        say(call("contacts_create", {"body": {"email": email}})),
        say(text="Created."),
        say(call("use_actions", {"action_ids": ["contacts_delete"]})),
        say(call("contacts_delete", {"path": {"identifier": email}})),
        say(text="Deleted."),
    )
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    app = e2e.App("", client)

    kept = batch_replay.run_scenarios("", "acme", keep, print, app, tag="sample1")
    assert email in llm.seen[0][0][-1]["content"]  # {base} is the tag itself, not tag + number
    assert kept.scenarios[0]["cleanup"].startswith("kept on purpose") and len(product.contacts) == 1

    cleaned = batch_replay.run_scenarios("", "acme", clean, print, app, tag="sample1")
    assert cleaned.scenarios[0]["cleanup"] == "checked: gone (404)" and product.contacts == {}


def test_a_settings_change_needs_no_cleanup(client, product, tmp_path):  # noqa: F811
    """No item created, so no delete: the report must not ask to check a delete by hand."""
    scenarios = tmp_path / "writes.json"
    scenarios.write_text(json.dumps({"scenarios": [{"name": "contact", "request": "Change the contact 1."}]}))
    product.contacts["1"] = {"id": 1, "email": "old@example.com"}
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["contacts_update"]})),
        say(call("contacts_update", {"path": {"identifier": "1"}, "body": {"email": "new@example.com"}})),
        say(text="Changed."),
    )
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    report = batch_replay.run_scenarios("", "acme", scenarios, print, e2e.App("", client), tag="replaytest")
    assert report.scenarios[0]["cleanup"] == "nothing to clean: only changes, no item was created"
