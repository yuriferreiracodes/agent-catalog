"""The end-to-end script against the real app (TestClient), a scripted LLM and a fake product."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from agentcatalog import e2e
from agentcatalog.api.app import create_app
from agentcatalog.api.deps import get_chat_llm
from agentcatalog.catalog.model import Parameter
from agentcatalog.verify.evidence_scan import scan_evidence

from . import test_agent
from .factories import action, meta
from .test_agent import ScriptedLLM, call, eduardo_script, say
from .test_replay import KEY, SID
from .test_replay import catalog as replay_catalog


class Product(test_agent.Product):
    """Contacts can be read by email too, and keep their lists."""

    def __init__(self):
        super().__init__()
        self.list_names = {"2": "Newsletter", "3": "VIP"}

    def api(self, request):
        path = request.url.path.removeprefix("/v3")
        if request.method == "POST" and path == "/contacts" and request.headers.get("api-key") == KEY:
            body = json.loads(request.content)
            new_id = str(len(self.contacts) + 1)
            self.contacts[new_id] = {"id": int(new_id), "email": body["email"], "listIds": body.get("listIds", [])}
            return httpx.Response(201, json={"id": int(new_id)})
        if path.startswith("/contacts/") and "@" in path and request.headers.get("api-key") == KEY:
            found = [c for c in self.contacts.values() if c["email"] == path.split("/")[-1]]
            if request.method == "DELETE" and found:
                del self.contacts[str(found[0]["id"])]
                return httpx.Response(204)
            return httpx.Response(200, json=found[0]) if found else httpx.Response(404, json={"message": "not found"})
        if path.startswith("/contacts/lists/") and request.headers.get("api-key") == KEY:
            list_id = path.split("/")[-1]
            if list_id in self.list_names:
                return httpx.Response(200, json={"id": int(list_id), "name": self.list_names[list_id]})
            return httpx.Response(404, json={"message": "List ID does not exist"})
        return super().api(request)


def catalog():
    private = [a for a in replay_catalog() if a.id == "web_permissions"]
    one_list = action(
        "contacts_get_list",
        "GET",
        "/contacts/lists/{listId}",
        parameters=[Parameter(name="listId", location="path", required=True, schema={"type": "integer"})],
    )
    return test_agent.catalog() + private + [one_list]


@pytest.fixture
def product():
    return Product()


@pytest.fixture
def client(mongo_settings, product, monkeypatch):
    monkeypatch.setattr(e2e, "GET_CONTACT", "contacts_get")
    monkeypatch.setattr(e2e, "DELETE_CONTACT", "contacts_delete")
    with TestClient(create_app(mongo_settings)) as c:
        c.app.state.replays.client_factory = lambda: httpx.Client(transport=httpx.MockTransport(product))
        c.portal.call(c.app.state.catalog.save, meta(), catalog(), "manual")
        vault = c.app.state.connections.vault
        vault.set_api_key("acme", "api-key", KEY)
        vault.set_session(
            "acme", {"sid": SID}, {}, "2999-01-01T00:00:00+00:00", "https://app.acme.test/web/permissions"
        )
        yield c


def anonymous(product):
    return httpx.Client(transport=httpx.MockTransport(product))  # no cookie, no key


def test_fresh_agent_private_step_proves_the_action_needs_the_session(client, product):
    llm = ScriptedLLM(
        say(call("search_actions", {"query": "permissions", "visibility": "private"})),
        say(call("use_actions", {"action_ids": ["web_permissions"]})),
        say(call("web_permissions", {})),
        say(text="You can export contacts."),
    )
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    step = e2e.agent_step("private", e2e.App("", client), "acme", "permissions?", "private", print, anonymous(product))
    assert step.ok, step.details
    assert step.details["runs"][0]["by_fresh_agent"] and step.details["runs"][0]["route"] == "private"
    assert step.details["without_credentials"] == [
        {"action": "web_permissions", "refused": True, "note": "without credentials: HTTP 302"}
    ]
    assert step.details["answer"] == "You can export contacts."


def test_a_private_endpoint_that_answers_anyone_fails_the_step(client):
    llm = ScriptedLLM(
        say(call("use_actions", {"action_ids": ["web_permissions"]})), say(call("web_permissions", {})), say(text="ok")
    )
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    open_to_all = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"canExport": True})))
    step = e2e.agent_step("private", e2e.App("", client), "acme", "q", "private", print, open_to_all)
    assert not step.ok and step.details["without_credentials"][0]["refused"] is False


def test_eduardo_writes_are_approved_checked_independently_and_cleaned_up(client, product, tmp_path):
    llm = ScriptedLLM(*eduardo_script())
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    step = e2e.eduardo_step(e2e.App("", client), "acme", print, cleanup=True)
    assert step.ok, step.details
    assert step.details["request"] == e2e.EDUARDO
    assert step.details["independent_check"]["contact_list_ids"] == [2]
    assert step.details["independent_check"]["contact_list_names"] == ["Newsletter"]
    assert step.details["independent_check"]["lists_created_in_this_run"] == []  # Newsletter existed
    assert step.details["cleanup"] == ["contacts_delete: passed (HTTP 204)"]
    assert product.contacts == {}

    report = e2e.Report("acme", "2026-01-01T00:00:00+00:00", [step])
    e2e.write_report(tmp_path / "e2e", report)
    text = (tmp_path / "e2e" / "report.json").read_text() + (tmp_path / "e2e" / "report.md").read_text()
    assert "eduardo@example.com" not in text and KEY not in text and "| PASS |" in text
    assert scan_evidence(tmp_path) == []


def test_eduardo_in_another_list_fails_the_step(client, product):
    """The request names the list: in *some* list is not enough, it must be the one named Newsletter."""
    product.list_names["2"] = "VIP"  # the list the agent used is not called Newsletter when read by id
    llm = ScriptedLLM(*eduardo_script())
    client.app.dependency_overrides[get_chat_llm] = lambda: llm
    step = e2e.eduardo_step(e2e.App("", client), "acme", print, cleanup=False)
    assert not step.ok
    assert step.details["independent_check"]["contact_list_names"] == ["VIP"]
    assert "NOT in a list named Newsletter" in step.summary
