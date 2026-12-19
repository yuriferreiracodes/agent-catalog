"""AI-guided exploration: an LLM looks at each screen of the signed-in web app and picks
the next step, like a curious user, to make the app call as many of its APIs as possible.

    loop:
      observe   -> visible links, buttons, tabs, menus (ids, text, link targets)
      decide    -> LLM, structured output: open / click / back / done + element id
      check     -> SafetyPolicy (the LLM proposes, the policy decides)
      act       -> Playwright; the recorder captures the calls (writes held back)
      measure   -> new calls? new page? -> next prompt, progress event

Works on products it has never seen: the prompt and the policy only use what any web
page shows. Link-following (`recorder.explore`) finds pages; this also opens tabs,
menus, filters and "create" forms (never submitted) that only appear after a click.

What the LLM gets: page paths, titles, element texts (emails and tokens hidden),
API paths found so far. Never cookies, headers or captured data.

"Submit forms" mode (off by default): one more step, `fill`, fills the open form with test
values (`replaytest...`, chosen by code from each field's type, never personal data), and the
form's save / create button may be clicked. The recorder holds every write back and answers
`200 {}`, so the app goes on and nothing reaches the product: the write becomes a private
action that is `not_run` until a user approves a real run and the app checks it.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from agentcatalog.discovery.endpoints import template
from agentcatalog.discovery.recorder import Recorder, SessionInvalid, in_domain, link_key, session_browser, settle
from agentcatalog.discovery.redact import EMBEDDED, REDACTED
from agentcatalog.discovery.safety import (
    Budget,
    Decision,
    Element,
    Limits,
    SafetyPolicy,
    Verdict,
    is_login_page,
    to_elements,
)
from agentcatalog.discovery.spec_finder import Emit, noop
from agentcatalog.discovery.url_guard import check_public_url
from agentcatalog.llm import LLM, LLMError

MAX_ELEMENTS = 120
MAX_LLM_FAILURES = 3
Decide = Callable[[dict[str, Any]], dict[str, Any]]

# Runs in the page: list what a user could click, tag each with an id we can find again.
OBSERVE_JS = """() => {
  document.querySelectorAll('[data-ac-id]').forEach(e => e.removeAttribute('data-ac-id'));
  const sel = 'a[href], button, [role=button], [role=tab], [role=menuitem], [role=link], [role=treeitem], ' +
              'summary, input, select, textarea, [aria-haspopup], [aria-expanded]';
  const out = []; let n = 0;
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0 || el.disabled || el.closest('[aria-hidden="true"]')) continue;
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none') continue;
    const text = (el.innerText || el.getAttribute('aria-label') || el.title || el.placeholder || el.value || '')
      .trim().replace(/\\s+/g, ' ').slice(0, 80);
    if (!text) continue;
    const id = 'e' + (n++);
    el.setAttribute('data-ac-id', id);
    out.push({id, tag: el.tagName.toLowerCase(), role: el.getAttribute('role') || '', text,
              href: el.tagName === 'A' ? el.href : '', type: (el.getAttribute('type') || '').toLowerCase(),
              in_form: !!el.closest('form'), in_nav: !!el.closest('nav, aside, header, [role=navigation]'),
              in_dialog: !!el.closest('[role=dialog], dialog, [aria-modal="true"]')});
    if (n >= 400) break;
  }
  const dialog = [...document.querySelectorAll('[role=dialog], dialog[open], [aria-modal="true"]')]
    .some(d => { const b = d.getBoundingClientRect();
                 return b.width > 0 && b.height > 0 && !d.closest('[aria-hidden="true"]'); });
  const fields = [...document.querySelectorAll('input, textarea, select')].filter(f => {
    const b = f.getBoundingClientRect();
    return b.width > 0 && b.height > 0 && !f.disabled && !f.readOnly && !f.value &&
           !['hidden', 'password', 'file', 'checkbox', 'radio', 'submit', 'button', 'image', 'reset'].includes(f.type);
  }).length;
  return {title: document.title, dialog, fields,
          headings: [...document.querySelectorAll('h1, h2')].slice(0, 6).map(h => h.innerText.trim().slice(0, 80)),
          elements: out};
}"""

# Runs in the page: the empty fields of the open dialog (or of the page's forms) a test value can go in.
FIELDS_JS = """() => {
  document.querySelectorAll('[data-ac-field]').forEach(e => e.removeAttribute('data-ac-field'));
  const dialogs = [...document.querySelectorAll('[role=dialog], dialog[open], [aria-modal="true"]')]
    .filter(d => { const b = d.getBoundingClientRect(); return b.width > 0 && b.height > 0; });
  const root = dialogs.length ? dialogs[dialogs.length - 1] : document;
  const skip = ['hidden', 'password', 'file', 'checkbox', 'radio', 'submit', 'button', 'image', 'reset',
                'color', 'range'];
  const out = []; let n = 0;
  for (const f of root.querySelectorAll('input, textarea, select')) {
    const b = f.getBoundingClientRect();
    if (b.width === 0 || b.height === 0 || f.disabled || f.readOnly || f.value || skip.includes(f.type)) continue;
    const label = f.labels && f.labels[0] ? f.labels[0].innerText : '';
    const id = 'f' + (n++);
    f.setAttribute('data-ac-field', id);
    out.push({id, tag: f.tagName.toLowerCase(), type: (f.getAttribute('type') || '').toLowerCase(),
              hint: [f.name, f.id, f.placeholder, f.getAttribute('aria-label'), label].join(' ').toLowerCase()});
    if (n >= 20) break;
  }
  return out;
}"""
# Right after a fill: buttons that close or leave the form are not offered, and the ones that
# create or save come first, so the form is really submitted (a real run clicked "Dismiss").
LEAVE_WORDS = re.compile(
    r"\b(dismiss|close|cancel|back|skip|not now|later|fechar|cancelar|voltar|pular|agora não|cerrar|volver|"
    r"fermer|annuler|retour|schließen|abbrechen|zurück|chiudi|annulla|indietro)\b|^[x×✕]$",
    re.IGNORECASE,
)
CREATE_WORDS = re.compile(
    r"\b(create|add|save|submit|confirm|ok|next|continue|done|finish|criar|adicionar|salvar|confirmar|próximo|"
    r"continuar|concluir|crear|añadir|guardar|siguiente|créer|ajouter|enregistrer|suivant|erstellen|hinzufügen|"
    r"speichern|weiter|crea|aggiungi|salva|avanti)\b",
    re.IGNORECASE,
)
NO_VALUE_HINTS = ("phone", "tel", "mobile", "sms", "whatsapp", "password", "card", "iban", "cvv")


def fill_value(field: dict[str, str], tag: str, today: str) -> str | None:
    """A safe test value for one field, from its type and name; None leaves it empty.
    Never a phone number or a password: nothing that could reach a real person or account."""
    kind, hint = field.get("type", ""), field.get("hint", "")
    if any(word in hint for word in NO_VALUE_HINTS) or kind == "tel":
        return None
    if kind == "email" or "mail" in hint:
        return f"{tag}@example.com"
    if kind == "number":
        return "1"
    if kind == "url" or "url" in hint or "website" in hint:
        return f"https://example.com/{tag}"
    if kind == "date":
        return today
    if kind == "datetime-local":
        return f"{today}T10:00"
    if kind == "time":
        return "10:00"
    return tag


def fill_form(page: Any, tag: str) -> int:
    """Fill the empty fields of the open form; returns how many were filled. Playwright types
    like a user, so the app's own field events run (a value set by script is often ignored)."""
    today = datetime.now(UTC).date().isoformat()
    filled = 0
    for item in page.evaluate(FIELDS_JS):
        locator = page.locator(f'[data-ac-field="{item["id"]}"]').first
        with contextlib.suppress(Exception):  # one odd field must not stop the form
            if item["tag"] == "select":
                if locator.locator("option").count() > 1:
                    locator.select_option(index=1, timeout=3000)
                    filled += 1
                continue
            value = fill_value(item, tag, today)
            if value is not None:
                locator.fill(value, timeout=3000)
                filled += 1
    return filled


SYSTEM = """You explore a signed-in web app to find every business feature: what a user can see and do.
The app records the network calls each screen makes, so the goal is to visit as many DIFFERENT
features as possible: every section of the main navigation, their sub-pages and tabs, list and
detail views, filters and "create / new" forms (forms are opened to see them, never submitted).

Each turn you get the current screen (elements with ids) and what was done so far. Pick ONE step:
- open: open a link (an element with a link target) to go to another page.
- click: click a button, tab, menu, expandable section or "new / create" button on this screen.
- back: leave the current dialog or go back to the previous page.
- done: nothing new is left to explore.

Rules: prefer areas and pages not visited yet; main navigation first, then tabs and sub-pages.
Do not repeat steps. Elements that are unsafe were already removed, and the app blocks any write,
so do not worry about data. Give a short reason. element_id is null for back and done."""

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["reason", "kind", "element_id"],
    "properties": {
        "reason": {"type": "string"},
        "kind": {"type": "string", "enum": ["open", "click", "back", "done"]},
        "element_id": {"type": ["string", "null"]},
    },
}


SUBMIT_SYSTEM = (
    SYSTEM.replace("(forms are opened to see them, never submitted)", "(forms are opened, filled and submitted)")
    + """

This run also finds what users can CREATE and CHANGE. One more step:
- fill: fill the open form with test values (the app picks them; element_id is null). Then click the
  form's save / create / add / next button to submit it.
Open "create / new / add / edit" forms of different features (a contact, a list, a campaign, a
template, a deal...), fill and submit each one once. The app holds every write back and answers
it with a fake success, so nothing reaches the product and the next screen may look empty: that
is expected, move on to another feature."""
)
SUBMIT_SCHEMA: dict[str, Any] = {
    **SCHEMA,
    "properties": {
        **SCHEMA["properties"],
        "kind": {"type": "string", "enum": ["open", "click", "back", "done", "fill"]},
    },
}


def llm_decider(llm: LLM, submit_forms: bool = False) -> Decide:
    system, schema = (SUBMIT_SYSTEM, SUBMIT_SCHEMA) if submit_forms else (SYSTEM, SCHEMA)

    def decide(screen: dict[str, Any]) -> dict[str, Any]:
        return llm.structured(system, json.dumps(screen, ensure_ascii=False), schema, "next_step")

    return decide


def rules_decider(submit_forms: bool = False) -> Decide:
    """No LLM: breadth first over what the screen offers. New pages from the navigation,
    then tabs and buttons of this page, then back. Less clever, same safety rules."""

    def decide(screen: dict[str, Any]) -> dict[str, Any]:
        last = screen["recent_steps"][-1].get("did") if screen["recent_steps"] else None
        if submit_forms and screen["screen"].get("empty_form_fields") and last not in ("fill", "back"):
            return {"reason": "fill the form with test values", "kind": "fill", "element_id": None}
        if screen["screen"]["dialog_open"] and not (submit_forms and last == "fill"):
            return {"reason": "close the dialog", "kind": "back", "element_id": None}
        visited = set(screen["visited_pages"])
        elements = screen["elements"]
        for element in elements:
            if "goes_to" in element and element["goes_to"] not in visited:
                return {"reason": "a page not visited yet", "kind": "open", "element_id": element["id"]}
        for element in elements:
            if "goes_to" not in element:
                return {"reason": "may load more data", "kind": "click", "element_id": element["id"]}
        recent = [s.get("did") for s in screen["recent_steps"][-2:]]
        if recent == ["back", "back"]:
            return {"reason": "nothing left", "kind": "done", "element_id": None}
        return {"reason": "nothing new here", "kind": "back", "element_id": None}

    return decide


@dataclass
class Step:
    number: int
    kind: str
    text: str
    page: str
    new_calls: int = 0
    new_endpoints: int = 0  # API endpoints never seen before in this run
    new_page: str | None = None
    blocked: str | None = None

    def summary(self) -> dict[str, Any]:
        out: dict[str, Any] = {"step": self.number, "did": self.kind, "on": self.page}
        if self.text:
            out["element"] = self.text
        if self.blocked:
            out["blocked"] = self.blocked
        else:
            out["result"] = f"+{self.new_calls} calls, {self.new_endpoints} new endpoints" + (
                f", new page {self.new_page}" if self.new_page else ""
            )
        return out


@dataclass
class Exploration:
    entries: list[dict[str, Any]] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    # link targets already opened: a link that redirects (/deals -> /onboarding) is not opened again
    opened: list[str] = field(default_factory=list)
    held: int = 0
    blocked: int = 0
    stop_reason: str = ""


def _hide(text: str) -> str:
    return EMBEDDED.sub(REDACTED, text)


def _path(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path or "/"
    return _hide(path + (f"#{parts.fragment}" if parts.fragment.startswith("/") else ""))


def _found_endpoints(recorder: Recorder) -> list[str]:
    seen: list[str] = []
    for entry in recorder.entries:
        request = entry["request"]
        key = f"{request['method']} {template(urlsplit(request['url']).path or '/')[0]}"
        if key not in seen:
            seen.append(key)
    return seen


MAX_SUBMIT_REFUSALS = 2  # after a fill, other steps are refused at most this many times in a row


def just_filled(exploration: Exploration, page_url: str) -> bool:
    """The last real step filled a form on this page: the next step must submit it. After two
    refused answers in a row the screen is shown as usual again, so a stuck form cannot stop the run."""
    refused = 0
    for step in reversed(exploration.steps):
        if step.blocked:
            refused += 1
            if refused > MAX_SUBMIT_REFUSALS - 1:
                return False
            continue
        return step.kind == "fill" and step.page == _path(page_url)
    return False


def submit_buttons(usable: list[Element]) -> list[Element]:
    """After a fill: only the buttons of the form (or of the open dialog), never the ones that
    close it, create / save first. Empty when the form has none: then the screen is shown as usual."""
    buttons = [
        e
        for e in usable
        if not e.href
        and (e.in_form or e.in_dialog)
        and (e.tag == "button" or e.role == "button" or e.type == "submit")
        and not LEAVE_WORDS.search(e.text.strip())
    ]
    return sorted(buttons, key=lambda e: not (e.type == "submit" or CREATE_WORDS.search(e.text)))


def screen_for_llm(
    observed: dict[str, Any],
    elements: dict[str, Element],
    policy: SafetyPolicy,
    page_url: str,
    exploration: Exploration,
    recorder: Recorder,
    budget: Budget,
) -> dict[str, Any]:
    """What the LLM sees: safe, untried elements only, values hidden, short history."""
    page_key = link_key(page_url)
    usable = [e for e in elements.values() if policy.usable(e, page_key)]
    usable.sort(key=lambda e: not e.in_nav)  # navigation first: it leads to new areas
    submit = submit_buttons(usable) if policy.submit_forms and just_filled(exploration, page_url) else []
    if submit:
        usable = submit
    return {
        "screen": {
            "page": _path(page_url),
            "title": _hide(str(observed.get("title", ""))[:100]),
            "headings": [_hide(h) for h in observed.get("headings", [])],
            "dialog_open": bool(observed.get("dialog")),
            **({"empty_form_fields": int(observed.get("fields") or 0)} if policy.submit_forms else {}),
            **(
                {"next": "You just filled this form: click its create / save button now (the first one listed)."}
                if submit
                else {}
            ),
        },
        "elements": [
            {
                "id": e.id,
                "kind": "link" if e.href else (e.role or e.tag),
                "text": _hide(e.text),
                **({"goes_to": _path(e.href)} if e.href else {}),
                **({"in_navigation": True} if e.in_nav else {}),
            }
            for e in usable[:MAX_ELEMENTS]
        ],
        "visited_pages": list(dict.fromkeys(exploration.pages + exploration.opened))[-60:],
        "recent_steps": [s.summary() for s in exploration.steps[-10:]],
        "api_calls_found": [_hide(k) for k in _found_endpoints(recorder)[-60:]],
        "left": {
            "steps": budget.limits.max_steps - budget.steps,
            "pages": budget.limits.max_pages - len(budget.pages),
        },
    }


def _parse(answer: dict[str, Any]) -> Decision:
    kind = answer.get("kind")
    if kind not in ("open", "click", "back", "done", "fill"):
        raise LLMError(f"unknown step kind {kind!r}")
    element_id = answer.get("element_id")
    return Decision(kind, str(element_id) if element_id else None, str(answer.get("reason", ""))[:200])


def _act(
    page: Any, decision: Decision, element: Element | None, observed: dict[str, Any], start_url: str, tag: str
) -> int:
    """Do the step; returns the number of fields filled (a `fill`), else 0."""
    if decision.kind == "fill":
        return fill_form(page, tag)
    if decision.kind == "open" and element is not None:
        page.goto(element.href, wait_until="domcontentloaded", timeout=30000)
    elif decision.kind == "click" and element is not None:
        page.locator(f'[data-ac-id="{element.id}"]').first.click(timeout=5000)
    elif decision.kind == "back":
        if observed.get("dialog"):
            page.keyboard.press("Escape")
        elif page.go_back(wait_until="domcontentloaded", timeout=30000) is None:
            page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
    return 0


def explore_with_ai(
    context: Any,
    recorder: Recorder,
    start_url: str,
    decide: Decide,
    limits: Limits,
    emit: Emit = noop,
    submit_forms: bool = False,
) -> Exploration:
    policy = SafetyPolicy(recorder.domain, submit_forms)
    budget = Budget(limits)
    result = Exploration()
    page = context.new_page()
    recorder.hold_writes = True
    recorder.fake_ok = submit_forms
    tag = "replaytest" + datetime.now(UTC).strftime("%d%H%M")  # test values: never personal data
    failures = 0
    try:
        page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
        settle(page)
        if is_login_page(page.url):
            raise SessionInvalid(
                "the app sent the browser to its login page: the session is expired or was logged out. "
                "Connect the browser session again."
            )
        result.pages.append(_path(page.url))
        budget.pages.add(link_key(page.url))
        emit(
            "explore",
            f"AI exploration started on {_path(page.url)} (limits: {limits.max_steps} steps, "
            f"{limits.max_pages} pages, {int(limits.max_seconds)} s)",
        )
        if submit_forms:
            emit(
                "explore",
                f"submit forms mode: forms are filled with test values ({tag}...) and submitted; "
                "every write is held back and answered 200 {}, nothing is sent",
            )

        while (reason := budget.stop_reason()) is None:
            observed = page.evaluate(OBSERVE_JS)
            elements = to_elements(observed.get("elements", []))
            screen = screen_for_llm(observed, elements, policy, page.url, result, recorder, budget)
            budget.llm_calls += 1
            try:
                decision = _parse(decide(screen))
                failures = 0
            except (LLMError, KeyError, TypeError, ValueError) as exc:
                failures += 1
                emit("llm", f"LLM answer not usable ({exc}); {failures}/{MAX_LLM_FAILURES}")
                if failures >= MAX_LLM_FAILURES:
                    reason = "the LLM failed too many times in a row"
                    break
                continue
            if decision.kind == "done":
                reason = f"the LLM says everything was explored ({decision.reason})"
                break

            budget.steps += 1
            element = elements.get(decision.element_id or "")
            step = Step(budget.steps, decision.kind, _hide(element.text) if element else "", _path(page.url))
            offered = {e["id"] for e in screen["elements"]}
            if screen["screen"].get("next") and (decision.kind != "click" or decision.element_id not in offered):
                # a filled form is submitted before anything else: going back here wastes the fill
                verdict = Verdict(False, "the form was just filled: click one of its create / save buttons")
            else:
                verdict = policy.check(decision, elements, link_key(page.url))
            if not verdict.allowed:
                step.blocked = verdict.reason
                result.blocked += 1
                budget.idle += 1
                result.steps.append(step)
                emit("blocked", f"step {step.number}: {decision.kind} refused: {verdict.reason}")
                continue

            calls_before, endpoints_before = len(recorder.entries), len(_found_endpoints(recorder))
            if decision.kind == "open" and element is not None:
                result.opened.append(_path(element.href))
            try:
                filled = _act(page, decision, element, observed, start_url, tag)
                if decision.kind == "fill":
                    step.text = f"{filled} fields"
                settle(page)
            except Exception as exc:  # a click that times out or a page that fails must not stop the run
                if element is not None:
                    policy.failed.add(element.signature)  # not offered again
                emit("step", f"step {step.number}: {decision.kind} '{step.text}' failed ({exc.__class__.__name__})")
            if not in_domain(page.url, recorder.domain) or is_login_page(page.url):
                page.goto(start_url, wait_until="domcontentloaded", timeout=30000)  # left the app: come back
                settle(page)

            step.new_calls = len(recorder.entries) - calls_before
            step.new_endpoints = len(_found_endpoints(recorder)) - endpoints_before
            key = link_key(page.url)
            if key not in budget.pages:
                budget.pages.add(key)
                step.new_page = _path(page.url)
                result.pages.append(step.new_page)
            # repeated calls are not progress: only a new endpoint or a new page is
            budget.idle = 0 if (step.new_endpoints or step.new_page) else budget.idle + 1
            result.steps.append(step)
            target = f" -> {step.new_page}" if step.new_page else ""
            emit(
                "step",
                f"step {step.number}: {decision.kind} '{step.text}' on {step.page}{target}: "
                f"+{step.new_calls} calls, {step.new_endpoints} new endpoints",
                reason=decision.reason,
            )
    finally:
        recorder.hold_writes = False
        recorder.fake_ok = False
        page.close()

    result.entries, result.held, result.stop_reason = recorder.entries, recorder.held, reason
    emit(
        "explored",
        f"AI exploration done: {len(result.steps)} steps, {len(result.pages)} pages, {len(recorder.entries)} calls, "
        f"{result.blocked} steps refused by the safety policy, {result.held} writes held back (not sent). "
        f"Stopped: {reason}",
        steps=len(result.steps),
        pages=len(result.pages),
        held=result.held,
        blocked=result.blocked,
    )
    return result


def ai_explore_with_session(
    start_url: str,
    cookies: dict[str, str],
    user_agent: str | None,
    limits: Limits,
    decide: Decide,
    emit: Emit = noop,
    check: Callable[[str], None] = check_public_url,
    submit_forms: bool = False,
) -> Exploration:
    with session_browser(start_url, cookies, user_agent, check) as (context, recorder):
        return explore_with_ai(context, recorder, start_url, decide, limits, emit, submit_forms)
