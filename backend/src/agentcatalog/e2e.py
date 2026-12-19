"""End-to-end check against a real account, through the running app's HTTP API only
(the same calls the web UI makes). `agentcatalog e2e` runs it and exports the evidence.

Steps:
1. the connected API key and session still work;
2. the public catalog matches the official spec (the independent verifier, live);
3. a fresh agent (new chat, catalog only) answers with public actions;
4. a fresh agent runs private actions (the web app's own API, with the session), and each
   private endpoint is called once more WITHOUT credentials: it must refuse, which shows
   the action really needs the signed-in session;
5. with --allow-writes: the acceptance request ("Create a contact for Eduardo ... add him
   to the Newsletter list"); every write is approved here (the flag is the owner's
   approval), then the script checks the result in the product itself, independently of
   the agent; with --cleanup the test contact and list are deleted afterwards.

The report goes to `evidence/<product>/e2e/` (JSON + Markdown), redacted like all evidence.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from agentcatalog.connections.secrets import redactor
from agentcatalog.discovery.redact import EMBEDDED, REDACTED
from agentcatalog.discovery.spec_finder import USER_AGENT
from agentcatalog.discovery.url_guard import guarded_client

PUBLIC_QUESTION = "How many contacts and how many contact lists does my account have?"
PRIVATE_QUESTION = (
    "Use only the web app's private actions (visibility private), not the public API: "
    "what permissions and limits does my account have?"
)
EDUARDO = "Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list"
EDUARDO_EMAIL = "eduardo@example.com"
LIST_NAME = "Newsletter"
YES = f"Yes, create the {LIST_NAME} list."
MAX_TURNS = 6
# the scenario's own actions (test data for the Brevo catalog; discovery code stays product-agnostic)
GET_CONTACT = "contacts_get_contact_info"
GET_LISTS = "contacts_get_lists"
GET_LIST = "contacts_get_list"
DELETE_CONTACT = "contacts_delete_contact"
DELETE_LIST = "contacts_delete_list"

Log = Callable[[str], None]


@dataclass
class Step:
    name: str
    ok: bool
    summary: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class Report:
    product: str
    started_at: str
    steps: list[Step] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(s.ok for s in self.steps)

    def add(self, step: Step, log: Log) -> None:
        self.steps.append(step)
        log(f"{'PASS' if step.ok else 'FAIL'} {step.name}: {step.summary}")


def hide(value: Any) -> Any:
    """Report text is evidence: no secrets, no emails or tokens (also the test email)."""
    text = redactor.redact(json.dumps(value, ensure_ascii=False))
    return json.loads(EMBEDDED.sub(REDACTED, text))


class App:
    """The running app's API."""

    def __init__(self, base_url: str, client: httpx.Client | None = None):
        self.http = client or httpx.Client(base_url=base_url, timeout=300)

    def call(self, method: str, path: str, body: Any = None) -> Any:
        response = self.http.request(method, path, json=body)
        if response.status_code >= 400:
            raise RuntimeError(f"{method} {path}: HTTP {response.status_code} {response.text[:300]}")
        return response.json()

    def run(self, product: str, action_id: str, inputs: dict[str, Any], confirm: bool = False) -> dict[str, Any]:
        body = {"inputs": inputs, "confirm": confirm}
        return self.call("POST", f"/api/catalogs/{product}/actions/{action_id}/run", body)

    def chat(self, product: str, first: str, approve: bool, answers: list[str], log: Log) -> dict[str, Any]:
        """A fresh agent: new chat, one request, approvals, short follow-up answers."""
        chat = self.call("POST", "/api/chats", {"product": product})
        log(f"  new chat {chat['id'][:8]} ({chat['model']}): {first}")
        view = self.call("POST", f"/api/chats/{chat['id']}/messages", {"text": first})
        answers = list(answers)
        for _ in range(MAX_TURNS):
            if view["pending"]:
                names = ", ".join(p["action_id"] for p in view["pending"])
                log(f"  {'approve' if approve else 'decline'}: {names}")
                view = self.call("POST", f"/api/chats/{chat['id']}/confirm", {"approve": approve})
            elif answers and _asks(view):
                answer = answers.pop(0)
                log(f"  answer: {answer}")
                view = self.call("POST", f"/api/chats/{chat['id']}/messages", {"text": answer})
            else:
                break
        return view

    def replays_of(self, product: str, view: dict[str, Any]) -> list[dict[str, Any]]:
        ids = [s["replay_id"] for s in view["steps"] if s.get("replay_id")]
        return [self.call("GET", f"/api/replays/{product}/{i}") for i in ids]


def _asks(view: dict[str, Any]) -> bool:
    """The agent's last word is a question to the user."""
    last = view["steps"][-1] if view["steps"] else {}
    return last.get("kind") == "assistant" and "?" in last.get("text", "")


def _steps_text(view: dict[str, Any]) -> list[str]:
    out = []
    for s in view["steps"]:
        if s["kind"] == "action":
            out.append(f"action {s['action_id']} via {s['route']}: {s['text']} -> {s['status']}")
        elif s["kind"] in ("user", "assistant", "search", "load", "declined", "error"):
            out.append(f"{s['kind']}: {s['text']}")
    return out


def _final_answer(view: dict[str, Any]) -> str:
    texts = [s["text"] for s in view["steps"] if s["kind"] == "assistant"]
    return texts[-1] if texts else ""


def anonymous_refuses(url: str, client: httpx.Client) -> tuple[bool, str]:
    """GET the action's URL with no cookie and no key: a private action must not answer with data."""
    if "{" in url:
        return True, "has path values: not repeated without credentials"
    try:
        response = client.get(url, follow_redirects=False)
    except Exception as exc:  # network error or blocked address: no data either way
        return True, f"no answer without credentials ({exc.__class__.__name__})"
    is_data = response.is_success and "html" not in response.headers.get("content-type", "")
    return not is_data, f"without credentials: HTTP {response.status_code}"


def check_connections(app: App, product: str) -> Step:
    status = app.call("POST", f"/api/connections/{product}/test")
    key = (status.get("api_key") or {}).get("test", {})
    session = (status.get("session") or {}).get("test", {})
    ok = bool(key.get("ok")) and bool(session.get("ok"))
    state = {True: "ok", False: "missing or failed"}
    summary = f"API key {state[bool(key.get('ok'))]}, session {state[bool(session.get('ok'))]}"
    return Step("connections", ok, summary, {"api_key": key.get("target"), "session": session.get("target")})


def check_coverage(app: App, product: str) -> Step:
    report = app.call("POST", f"/api/catalogs/{product}/verifications")
    s = report["summary"]
    summary = (
        f"{s['exact']}/{s['official_operations']} official operations exact, coverage {s['coverage_percent']}%, "
        f"{s['mismatches']} mismatches, {s['missing']} missing, {s['duplicate_errors']} duplicates"
    )
    return Step("public API coverage", bool(report["ok"]), summary, {"summary": s, "sources": len(report["sources"])})


def agent_step(name: str, app: App, product: str, question: str, want: str, log: Log, anon: httpx.Client) -> Step:
    view = app.chat(product, question, approve=False, answers=[], log=log)
    records = app.replays_of(product, view)
    passed = [r for r in records if r["status"] == "passed"]
    matching = [r for r in passed if r["visibility"] == want or (want == "public" and r["visibility"] == "both")]
    details: dict[str, Any] = {
        "question": question,
        "steps": _steps_text(view),
        "answer": _final_answer(view),
        "runs": [
            {
                "action": r["action_id"],
                "visibility": r["visibility"],
                "route": r["route"],
                "endpoint": r["endpoint"],
                "status": r["status"],
                "by_fresh_agent": r["by_fresh_agent"],
                "evidence": f"replays/{r['id']}.json",
            }
            for r in records
        ],
    }
    ok = bool(matching) and all(r["by_fresh_agent"] for r in records)
    if want == "private":
        refusals = []
        for r in matching:
            action = app.call("GET", f"/api/catalogs/{product}/actions/{r['action_id']}")
            if r["route"] != "private" or action["method"] != "GET":
                continue
            refused, note = anonymous_refuses(action["base_url"] + action["path"], anon)
            refusals.append({"action": r["action_id"], "refused": refused, "note": note})
            ok = ok and refused
        details["without_credentials"] = refusals
    summary = (
        f"{len(matching)} {want} action(s) passed by a fresh agent ({', '.join(r['action_id'] for r in matching)})"
    )
    return Step(name, ok, summary, details)


def _list_ids(app: App, product: str) -> set[int]:
    record = app.run(product, GET_LISTS, {"query": {"limit": 50}})
    body = record["samples"][0]["response"]["body"] if record.get("samples") else {}
    lists = body.get("lists", []) if isinstance(body, dict) else []
    return {item["id"] for item in lists if isinstance(item, dict) and isinstance(item.get("id"), int)}


def _list_names(app: App, product: str, list_ids: list[Any]) -> dict[Any, str | None]:
    """The name of each list the contact is in, read one by one: a list of lists is cut in the
    evidence, and the request names the list, so being in *some* list proves nothing."""
    names: dict[Any, str | None] = {}
    for list_id in list_ids:
        record = app.run(product, GET_LIST, {"path": {"listId": list_id}})
        body = record["samples"][0]["response"]["body"] if record.get("samples") else {}
        names[list_id] = body.get("name") if record["status"] == "passed" and isinstance(body, dict) else None
    return names


def eduardo_step(app: App, product: str, log: Log, cleanup: bool) -> Step:
    lists_before = _list_ids(app, product)
    view = app.chat(product, EDUARDO, approve=True, answers=[YES], log=log)
    records = app.replays_of(product, view)
    writes = [r for r in records if r["effect"] != "read"]
    details: dict[str, Any] = {
        "request": EDUARDO,
        "steps": _steps_text(view),
        "answer": _final_answer(view),
        "runs": [
            {
                "action": r["action_id"],
                "effect": r["effect"],
                "status": r["status"],
                "check": (r["verification"] or {}).get("message"),
                "evidence": f"replays/{r['id']}.json",
            }
            for r in records
        ],
    }
    # independent check in the product, not by the agent: the contact exists and is in the list
    contact = app.run(product, GET_CONTACT, {"path": {"identifier": EDUARDO_EMAIL}})
    contact_body = contact["samples"][0]["response"]["body"] if contact.get("samples") else {}
    in_lists = contact_body.get("listIds") if isinstance(contact_body, dict) else None
    created_lists = sorted(_list_ids(app, product) - lists_before)
    names = _list_names(app, product, in_lists if isinstance(in_lists, list) else [])
    in_newsletter = [
        i for i, name in names.items() if isinstance(name, str) and name.casefold() == LIST_NAME.casefold()
    ]
    details["independent_check"] = {
        "contact": f"{GET_CONTACT}: {contact['status']} ({contact['message']})",
        "contact_list_ids": in_lists,
        "contact_list_names": [names[i] for i in names],
        f"in_{LIST_NAME.lower()}": bool(in_newsletter),
        "lists_created_in_this_run": created_lists,
        "evidence": f"replays/{contact['id']}.json",
    }
    ok = (
        contact["status"] == "passed"
        and bool(in_newsletter)
        and all(w["status"] == "passed" for w in writes)
        and writes
    )
    if cleanup and contact["status"] == "passed":
        removed = app.run(product, DELETE_CONTACT, {"path": {"identifier": EDUARDO_EMAIL}}, confirm=True)
        details["cleanup"] = [f"{DELETE_CONTACT}: {removed['status']} ({removed['message']})"]
        for list_id in created_lists:  # only lists this run created
            gone = app.run(product, DELETE_LIST, {"path": {"listId": list_id}}, confirm=True)
            details["cleanup"].append(f"{DELETE_LIST} {list_id}: {gone['status']} ({gone['message']})")
    summary = (
        f"{len(writes)} write(s) approved and passed ({', '.join(w['action_id'] for w in writes)}); "
        f"contact found in the product, in {LIST_NAME} ({in_newsletter})"
        if in_newsletter
        else f"contact NOT in a list named {LIST_NAME} (its lists: {list(names.values())})"
    )
    return Step("fresh agent: Eduardo (writes)", bool(ok), summary, details)


def run_e2e(
    base_url: str,
    product: str,
    allow_writes: bool,
    cleanup: bool,
    log: Log = print,
    app: App | None = None,
    anon: httpx.Client | None = None,
) -> Report:
    app = app or App(base_url)
    anon = anon or guarded_client(USER_AGENT, timeout=20)
    report = Report(product, datetime.now(UTC).isoformat(timespec="seconds"))
    report.add(check_connections(app, product), log)
    report.add(check_coverage(app, product), log)
    report.add(agent_step("fresh agent: public actions", app, product, PUBLIC_QUESTION, "public", log, anon), log)
    report.add(agent_step("fresh agent: private actions", app, product, PRIVATE_QUESTION, "private", log, anon), log)
    if allow_writes:
        report.add(eduardo_step(app, product, log, cleanup), log)
    else:
        log("SKIP fresh agent: Eduardo (writes): add --allow-writes to create a test contact and list")
    return report


def write_report(directory: Path, report: Report) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    data = hide(
        {
            "product": report.product,
            "started_at": report.started_at,
            "ok": report.ok,
            "redacted": True,
            "steps": [s.__dict__ for s in report.steps],
        }
    )
    (directory / "report.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    lines = [
        f"# End-to-end check: {report.product}",
        "",
        f"Run at {report.started_at} against a real account, through the app's HTTP API. "
        f"Result: **{'PASS' if report.ok else 'FAIL'}**.",
        "",
        "| Step | Result | Summary |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {s['name']} | {'PASS' if s['ok'] else 'FAIL'} | {s['summary']} |" for s in data["steps"]]
    for s in data["steps"]:
        lines += ["", f"## {s['name']}", ""]
        for key, value in s["details"].items():
            if isinstance(value, list):
                lines += [f"**{key}**:", ""] + [f"- {_md(v)}" for v in value] + [""]
            else:
                lines += [f"**{key}**: {_md(value)}", ""]
    (directory / "report.md").write_text("\n".join(lines).rstrip() + "\n")


def _md(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return re.sub(r"\s+", " ", text).replace("|", "\\|")
