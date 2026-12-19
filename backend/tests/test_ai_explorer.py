"""AI-guided exploration: the safety policy, the limits, and a real browser run on a
small single-page app with a scripted "LLM" (and the real OpenAI client against a fake server)."""

import json
import time

import httpx
import pytest

from agentcatalog.discovery.ai_explorer import (
    SCHEMA,
    ai_explore_with_session,
    fill_value,
    llm_decider,
    rules_decider,
)
from agentcatalog.discovery.recorder import Recorder, SessionInvalid
from agentcatalog.discovery.safety import Budget, Decision, Element, Limits, SafetyPolicy, to_elements
from agentcatalog.llm import LLMError, OpenAIClient

from . import fake_web_app
from .test_recorder import ALLOW_LOCAL, needs_browser

SID = {"sid": "s3cret-session-value"}


# -- safety policy (no browser) -----------------------------------------------------------


def el(text, tag="button", **kw):
    return Element(id="e1", tag=tag, text=text, **kw)


@pytest.mark.parametrize(
    "element",
    [
        el("Delete all contacts"),
        el("Remove"),
        el("Send campaign"),
        el("Publish"),
        el("Log out"),
        el("Sign out"),
        el("Upgrade plan"),
        el("Buy credits"),
        el("Unsubscribe"),
        el("Import contacts"),
        el("Export"),
        el("Save"),
        el("Invite a user"),
        el("Confirm"),
        el("Atualizar plano"),
        el("Métodos de pagamento", role="tab"),
        el("Gerencie seu plano e créditos"),
        el("Excluir lista"),
        el("Enviar campanha"),
        el("Sair"),
        el("Eliminar contacto"),
        el("Cerrar sesión"),
        el("Supprimer"),
        el("Envoyer la campagne"),
        el("Löschen"),
        el("Abmelden"),
        el("Elimina"),
        el("Plan", tag="a", href="https://app.acme.test/billing/account/plans"),
        el("Plans", tag="a", href="https://app.acme.test/account/upgrade"),
        el("Email", tag="input"),
        el("Country", tag="select"),
        el("Search", role="searchbox", tag="div"),
        el("Next", type="submit"),
        el("Continue", in_form=True),
        el("Partner", tag="a", href="https://elsewhere.test/x"),
        el("Mail us", tag="a", href="mailto:a@b.co"),
        el("Run", tag="a", href="javascript:void(0)"),
        el("Settings", tag="a", href="https://app.acme.test/account/delete"),
        el("Account", tag="a", href="https://login.acme.test/"),
    ],
    ids=lambda e: e.text,
)
def test_risky_elements_are_refused(element):
    policy = SafetyPolicy("acme.test")
    assert policy.element_risk(element) is not None
    verdict = policy.check(Decision("click", "e1"), {"e1": element}, "page")
    assert not verdict.allowed


@pytest.mark.parametrize(
    "element",
    [
        el("Lists", role="tab"),
        el("Show more"),
        el("Create contact"),
        el("Filters"),
        el("Contacts", tag="a", href="https://app.acme.test/contacts"),
        el("Connections", tag="a", href="https://app.acme.test/connections"),  # not "connect"
        el("Senders", tag="a", href="https://app.acme.test/senders"),  # not "send"
        el("Remetentes, domínio, IPs"),
        el("Listas", role="tab"),
        el("Uso e plano"),
        el("Configurações"),
    ],
    ids=lambda e: e.text,
)
def test_safe_elements_are_allowed_once(element):
    policy = SafetyPolicy("acme.test")
    assert policy.element_risk(element) is None
    assert policy.check(Decision("click", "e1"), {"e1": element}, "page").allowed
    again = policy.check(Decision("click", "e1"), {"e1": element}, "page")
    assert not again.allowed and "already tried" in again.reason
    assert policy.check(Decision("click", "e1"), {"e1": element}, "other page").allowed


def test_navigation_is_tried_once_in_the_whole_run_and_failures_are_not_offered_again():
    policy = SafetyPolicy("acme.test")
    menu = el("CRM", tag="a", href="https://app.acme.test/crm", in_nav=True)
    assert policy.check(Decision("open", "e1"), {"e1": menu}, "page a").allowed
    assert not policy.usable(menu, "page b")
    assert not policy.check(Decision("open", "e1"), {"e1": menu}, "page b").allowed
    stuck = el("Personal settings")
    policy.failed.add(stuck.signature)
    assert not policy.usable(stuck, "page c")
    assert not policy.check(Decision("click", "e1"), {"e1": stuck}, "page c").allowed


def test_unknown_element_and_open_on_a_button_are_refused():
    policy = SafetyPolicy("acme.test")
    assert "no element" in policy.check(Decision("click", "e9"), {}, "p").reason
    assert "only links" in policy.check(Decision("open", "e1"), {"e1": el("Lists")}, "p").reason
    assert policy.check(Decision("back"), {}, "p").allowed


def test_page_items_become_elements():
    items = [{"id": "e0", "tag": "A", "text": "x" * 200, "href": "https://a.test/", "in_nav": True}, {"tag": "b"}]
    elements = to_elements(items)
    assert list(elements) == ["e0"] and elements["e0"].tag == "a" and len(elements["e0"].text) == 80


def test_limits():
    with pytest.raises(ValueError):
        Limits(max_steps=0)
    budget = Budget(Limits(max_steps=2, max_idle_steps=3))
    assert budget.stop_reason() is None
    budget.steps = 2
    assert "step limit" in budget.stop_reason()
    budget = Budget(Limits(max_idle_steps=3))
    budget.idle = 3
    assert "nothing new" in budget.stop_reason()
    budget = Budget(Limits(max_seconds=0.01))
    time.sleep(0.02)
    assert "time limit" in budget.stop_reason()
    budget = Budget(Limits(max_pages=1))
    budget.pages.add("p")
    assert "page limit" in budget.stop_reason()


# -- real browser, scripted LLM ---------------------------------------------------------


@pytest.fixture
def app():
    url, server = fake_web_app.start()
    yield url
    server.shutdown()


def scripted(order, screens):
    """Picks the first element whose text is next in `order`; closes dialogs; then done."""

    def decide(screen):
        screens.append(screen)
        if screen["screen"]["dialog_open"]:
            return {"reason": "close the form", "kind": "back", "element_id": None}
        by_text = {e["text"]: e for e in screen["elements"]}
        for text in order:
            if text in by_text:
                element = by_text[text]
                return {
                    "reason": f"explore {text}",
                    "kind": "open" if "goes_to" in element else "click",
                    "element_id": element["id"],
                }
        return {"reason": "all seen", "kind": "done", "element_id": None}

    return decide


@needs_browser
def test_ai_exploration_finds_click_only_features_and_never_writes(app):
    screens, events = [], []
    order = ["Lists", "Segments", "Show more", "Create contact", "Reports"]
    result = ai_explore_with_session(
        f"{app}/app",
        SID,
        None,
        Limits(max_steps=20),
        scripted(order, screens),
        lambda stage, message, **_: events.append((stage, message)),
        check=ALLOW_LOCAL,
    )
    calls = {(e["request"]["method"], e["request"]["url"].removeprefix(app).split("?")[0]) for e in result.entries}
    # only reachable by clicking: link-following would miss them
    for path in ("/api/v1/lists", "/api/v1/segments", "/api/v1/contacts", "/api/v1/contact-attributes"):
        assert ("GET", path) in calls, path
    assert ("GET", "/api/v1/reports/summary") in calls  # a page opened from the navigation
    assert "/app/reports" in result.pages
    assert "everything was explored" in result.stop_reason

    # the LLM never saw dangerous elements, form fields or the external link
    seen = {e["text"] for s in screens for e in s["elements"]}
    for text in ("Delete all contacts", "Send campaign", "Log out", "Save", "Email", "Partner site", "Email us"):
        assert text not in seen, text
    assert {"Lists", "Segments", "Create contact", "Reports"} <= seen
    assert "s3cret" not in json.dumps(screens)

    hits = fake_web_app.Handler.hits
    assert not [h for h in hits if h.startswith(("POST", "DELETE")) or "logout" in h]
    assert any(stage == "step" for stage, _ in events) and events[-1][0] == "explored"


@needs_browser
def test_rules_explorer_clicks_tabs_and_pages_safely(app):
    result = ai_explore_with_session(f"{app}/app", SID, None, Limits(max_steps=30), rules_decider(), check=ALLOW_LOCAL)
    paths = {e["request"]["url"].removeprefix(app).split("?")[0] for e in result.entries}
    assert {"/api/v1/lists", "/api/v1/segments", "/api/v1/contact-attributes", "/api/v1/reports/summary"} <= paths
    assert not [h for h in fake_web_app.Handler.hits if h.startswith(("POST", "DELETE")) or "logout" in h]
    assert result.stop_reason
    # a link that redirects to a known page is opened once, not again from every page
    assert sum(1 for h in fake_web_app.Handler.hits if h == "GET /app/deals") == 1


@needs_browser
def test_refused_steps_and_llm_failures_stop_the_run(app):
    answers = iter(
        [
            {"reason": "try", "kind": "click", "element_id": "e999"},  # no such element: refused
            {"reason": "?", "kind": "fly", "element_id": None},  # not a valid step
            {"oops": True},
            {"reason": "?", "kind": "fly", "element_id": None},
        ]
    )
    events = []
    result = ai_explore_with_session(
        f"{app}/app",
        SID,
        None,
        Limits(),
        lambda screen: next(answers),
        lambda stage, message, **_: events.append(stage),
        check=ALLOW_LOCAL,
    )
    assert result.blocked == 1 and "failed too many times" in result.stop_reason
    assert events.count("llm") == 3


@needs_browser
def test_idle_limit_stops_a_looping_llm(app):
    decide = lambda screen: {"reason": "again", "kind": "back", "element_id": None}  # noqa: E731
    result = ai_explore_with_session(f"{app}/app", SID, None, Limits(max_idle_steps=3), decide, check=ALLOW_LOCAL)
    assert "3 steps in a row found nothing new" in result.stop_reason and len(result.steps) == 3


@needs_browser
def test_expired_session_is_reported(app):
    with pytest.raises(SessionInvalid):
        ai_explore_with_session(f"{app}/app", {"sid": "old"}, None, Limits(), lambda s: {}, check=ALLOW_LOCAL)


# -- the LLM decider with the real OpenAI client -----------------------------------------


def test_llm_decider_sends_a_strict_schema_and_reads_the_answer():
    sent = []

    def openai(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        answer = {"reason": "new area", "kind": "click", "element_id": "e3"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]})

    llm = OpenAIClient("sk-test", "model-x", httpx.Client(transport=httpx.MockTransport(openai)))
    decide = llm_decider(llm)
    assert decide({"screen": {"page": "/"}, "elements": []})["element_id"] == "e3"
    body = sent[0]
    assert body["response_format"]["json_schema"] == {"name": "next_step", "strict": True, "schema": SCHEMA}
    assert body["model"] == "model-x" and body["temperature"] == 0

    failing = OpenAIClient("sk-test", "m", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429))))
    with pytest.raises(LLMError, match="429"):
        llm_decider(failing)({})


# -- "submit forms" mode: fill and submit, every write held back --------------------------


def test_submit_mode_allows_a_form_save_but_never_a_destructive_or_costly_button():
    off, on = SafetyPolicy("acme.test"), SafetyPolicy("acme.test", submit_forms=True)
    save = Element(id="s", tag="button", text="Save", type="submit", in_form=True)
    assert off.element_risk(save) == "forms are never submitted"
    assert on.element_risk(save) is None
    for text in ("Delete all contacts", "Send campaign", "Save and send", "Publish", "Pay now", "Invite users"):
        assert on.element_risk(Element(id="x", tag="button", text=text, in_form=True)) is not None, text
    assert on.element_risk(Element(id="f", tag="input", text="Email")) == "form fields are never touched"
    assert on.element_risk(Element(id="u", tag="input", text="CSV", type="file")) is not None


def test_fill_is_refused_unless_the_mode_is_on_and_happens_once_per_page():
    off, on = SafetyPolicy("acme.test"), SafetyPolicy("acme.test", submit_forms=True)
    assert not off.check(Decision("fill"), {}, "/app").allowed
    assert on.check(Decision("fill"), {}, "/app").allowed
    assert not on.check(Decision("fill"), {}, "/app").allowed  # already filled: submit it
    assert on.check(Decision("fill"), {}, "/app/lists").allowed


@pytest.mark.parametrize(
    "field, value",
    [
        ({"type": "email", "hint": "email"}, "replaytest1@example.com"),
        ({"type": "text", "hint": "contact e-mail"}, "replaytest1@example.com"),
        ({"type": "text", "hint": "list name"}, "replaytest1"),
        ({"type": "number", "hint": "quantity"}, "1"),
        ({"type": "url", "hint": ""}, "https://example.com/replaytest1"),
        ({"type": "date", "hint": ""}, "2026-12-20"),
        ({"type": "tel", "hint": "number"}, None),  # never a phone number: it could reach a person
        ({"type": "text", "hint": "mobile phone"}, None),
        ({"type": "text", "hint": "card number"}, None),
    ],
)
def test_test_values_come_from_the_field_type_and_are_never_personal(field, value):
    assert fill_value(field, "replaytest1", "2026-12-20") == value


class FakeRoute:
    def __init__(self):
        self.did = None

    def continue_(self):
        self.did = "sent"

    def abort(self, reason):
        self.did = "aborted"

    def fulfill(self, status, content_type, body):
        self.did = f"faked {status} {body}"


class FakeRequest:
    def __init__(self, method, url, resource_type="fetch"):
        self.method, self.url, self.resource_type = method, url, resource_type
        self.headers, self.post_data = {"content-type": "application/json"}, '{"name": "x"}'


@pytest.mark.parametrize("fake_ok", [False, True])
def test_held_writes_never_leave_for_any_domain(fake_ok):
    recorder = Recorder("acme.test", resolve=lambda url: None)
    recorder.hold_writes, recorder.fake_ok = True, fake_ok
    cases = {
        "own api": FakeRequest("POST", "https://api.acme.test/contacts"),
        "other domain": FakeRequest("POST", "https://tracker.other.test/collect"),
        "form post": FakeRequest("POST", "https://app.acme.test/save", "document"),
        "beacon": FakeRequest("POST", "https://api.acme.test/beacon", "ping"),
        "read": FakeRequest("GET", "https://api.acme.test/contacts"),
    }
    done = {}
    for name, request in cases.items():
        route = FakeRoute()
        recorder._route(route, request)
        done[name] = route.did
    fake = "faked 200 {}" if fake_ok else "aborted"
    assert done == {
        "own api": fake,
        "other domain": fake,
        "form post": "aborted",
        "beacon": "aborted",
        "read": "sent",
    }
    assert recorder.held == 1 and recorder.entries[0]["_notSent"]  # only the product's own API call is kept


@needs_browser
def test_submit_mode_fills_and_submits_a_form_and_the_write_is_held_back(app):
    """Like the real Brevo run: after the fill the LLM wants to leave the form (back, Close).
    Only the form's create / save buttons are offered, and leaving is refused, so it is submitted."""
    screens = []

    def decide(screen):
        screens.append(screen)
        by_text = {e["text"]: e for e in screen["elements"]}
        done = [s.get("did") for s in screen["recent_steps"]]
        if "Create contact" in by_text and "fill" not in done:
            return {"reason": "open the form", "kind": "click", "element_id": by_text["Create contact"]["id"]}
        if screen["screen"].get("empty_form_fields") and "fill" not in done:
            return {"reason": "fill it", "kind": "fill", "element_id": None}
        if screen["screen"].get("next") and done[-1] == "fill":
            return {"reason": "leave the form", "kind": "back", "element_id": None}  # refused
        if "Close" in by_text:
            return {"reason": "close it", "kind": "click", "element_id": by_text["Close"]["id"]}
        if "Save" in by_text and "Save" not in [s.get("element") for s in screen["recent_steps"]]:
            return {"reason": "submit it", "kind": "click", "element_id": by_text["Save"]["id"]}
        return {"reason": "all seen", "kind": "done", "element_id": None}

    result = ai_explore_with_session(
        f"{app}/app", SID, None, Limits(max_steps=10), decide, check=ALLOW_LOCAL, submit_forms=True
    )
    after_fill = [s for s in screens if s["screen"].get("next")]
    assert after_fill and all([e["text"] for e in s["elements"]] == ["Save"] for s in after_fill)  # no Close
    assert [s.blocked for s in result.steps if s.kind == "back"] == [
        "the form was just filled: click one of its create / save buttons"
    ]
    held = [e for e in result.entries if e.get("_notSent")]
    assert [(e["request"]["method"], e["request"]["url"].removeprefix(app)) for e in held] == [
        ("POST", "/api/v1/contacts")
    ]
    assert result.held == 1
    assert [s.text for s in result.steps if s.kind == "fill"] == ["1 fields"]
    hits = fake_web_app.Handler.hits
    assert not [h for h in hits if h.startswith(("POST", "DELETE"))]  # found, never sent
    seen = {e["text"] for s in screens for e in s["elements"]}
    assert "Delete all contacts" not in seen and "Send campaign" not in seen


def test_after_a_fill_only_the_form_buttons_are_offered_and_two_refusals_release_it():
    from agentcatalog.discovery.ai_explorer import Exploration, Step, just_filled, submit_buttons

    elements = [
        Element(id="1", tag="button", text="Dismiss", in_dialog=True),
        Element(id="2", tag="button", text="Fechar", in_form=True),
        Element(id="3", tag="a", text="Contacts", href="https://app.acme.test/contacts", in_nav=True),
        Element(id="4", tag="button", text="Help", in_dialog=True),
        Element(id="5", tag="button", text="Criar lista", in_dialog=True),
        Element(id="6", tag="button", text="×", in_dialog=True),
    ]
    assert [e.text for e in submit_buttons(elements)] == ["Criar lista", "Help"]

    page = "https://app.acme.test/lists"
    run = Exploration(steps=[Step(1, "fill", "2 fields", "/lists")])
    assert just_filled(run, page) and not just_filled(run, "https://app.acme.test/other")
    run.steps.append(Step(2, "back", "", "/lists", blocked="the form was just filled"))
    assert just_filled(run, page)  # one refusal: still waiting for the submit
    run.steps.append(Step(3, "back", "", "/lists", blocked="the form was just filled"))
    assert not just_filled(run, page)  # two in a row: the screen is shown as usual again
