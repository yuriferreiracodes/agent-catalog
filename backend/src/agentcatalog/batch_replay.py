"""Batch replay: fresh agents re-run the catalog's actions on a real account, through the running
app's HTTP API only (like the UI and the e2e check). `agentcatalog replay-batch` runs it.

Each batch is a NEW chat (a fresh agent that knows only the catalog). It gets a short list of action ids
and must load them, fill their inputs from the account (reading a list first when an id is needed) and
run them. Writes are always declined here, so no data changes. Every run is a replay record with
`by_fresh_agent`, saved as evidence like any other.

Writes (`--writes FILE`): each scenario from a data file is one plain request to a fresh agent that creates
a test item, changes it and deletes it. The script approves (the flag is the owner's approval); the app checks
every write in the product, a delete by reading the item back (404), so nothing is left.
Sample data (a scenario with `"keep": true`): it only creates, so the reads that need a real id (a deal, a
campaign...) have one in the next read run. `{base}` is the run's tag (`--tag`), the same in every scenario, so a
later cleanup file with the same tag finds the items by name and deletes them (checked: 404).

The report (`evidence/<product>/replay-batch/`) gives one line per action with its result and the reason
when it did not pass, plus the LLM tokens used, so the cost of a full run can be planned.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agentcatalog.e2e import App, Log, _md, hide

PROMPT = (
    "Replay test. Run each of these catalog actions once, with real values from my account:\n{ids}\n"
    "For each one: load it with use_actions, fill its required inputs (if it needs an id, run an action that "
    "lists those items first and take a real id from the result) and run it. Only read: do not change any "
    "data. When an action cannot run (it needs data my account does not have, or the product refuses it), "
    "go on with the next one. At the end, write one line per action: id - result - short reason."
)
GO_ON = "Go on with the actions from my list that you did not run yet."
TOKEN_FIELDS = ("calls", "input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens")


@dataclass
class ActionResult:
    action_id: str
    visibility: str
    status: str  # passed / failed / unverified / not_run (the agent did not run it)
    route: str = ""
    message: str = ""
    evidence: str = ""
    chat: str = ""
    effect: str = "read"


@dataclass
class BatchReport:
    product: str
    started_at: str
    model: str = ""
    results: list[ActionResult] = field(default_factory=list)
    extra_runs: int = 0  # actions outside the list the agents ran to find ids
    usage: Counter = field(default_factory=Counter)
    scenarios: list[dict[str, Any]] = field(default_factory=list)  # write scenarios: request, writes, cleanup

    def counts(self) -> dict[str, int]:
        return dict(Counter(r.status for r in self.results))


def pick_reads(
    actions: Iterable[dict[str, Any]],
    visibility: str | None,
    offset: int,
    limit: int | None,
    ids: list[str] | None = None,
) -> list:
    """Read actions only (no data change), in a stable order; `visibility` filters like the catalog page,
    `ids` picks some actions again (for example after a fix)."""
    reads = sorted((a for a in actions if a["effect"] == "read"), key=lambda a: a["id"])
    if ids:
        reads = [a for a in reads if a["id"] in ids]
    if visibility:
        reads = [a for a in reads if a["visibility"] == visibility]
    end = offset + limit if limit else None
    return reads[offset:end]


def _best(records: list[dict[str, Any]]) -> dict[str, Any]:
    """When an agent ran an action twice, keep its best try."""
    rank = {"passed": 0, "unverified": 1, "failed": 2}
    return min(records, key=lambda r: rank.get(r["status"], 3))


def run_batch(app: App, product: str, batch: list[dict[str, Any]], report: BatchReport, log: Log) -> None:
    ids = [a["id"] for a in batch]
    view = app.chat(product, PROMPT.format(ids="\n".join(f"- {i}" for i in ids)), approve=False, answers=[], log=log)
    records = app.replays_of(product, view)
    if any(a not in {r["action_id"] for r in records} for a in ids) and _stopped(view):
        view = app.call("POST", f"/api/chats/{view['id']}/messages", {"text": GO_ON})
        records = app.replays_of(product, view)
    report.model = view.get("model") or report.model
    _add_usage(report, view)
    by_action: dict[str, list[dict[str, Any]]] = {}
    for r in records:
        by_action.setdefault(r["action_id"], []).append(r)
    report.extra_runs += len([a for a in by_action if a not in ids])
    reasons = agent_reasons(view)
    chat = view["id"][:8]  # a full id looks like a token to the redaction
    for action in batch:
        runs = by_action.get(action["id"])
        if not runs:
            reason = reasons.get(action["id"], "the agent did not run it")
            report.results.append(
                ActionResult(action["id"], action["visibility"], "not_run", message=reason, chat=chat)
            )
            continue
        best = _best(runs)
        report.results.append(
            ActionResult(
                action["id"],
                action["visibility"],
                best["status"] if best["by_fresh_agent"] else "not_run",
                route=best["route"],
                message=best["message"],
                evidence=f"replays/{best['id']}.json",
                chat=chat,
            )
        )
    done = Counter(r.status for r in report.results[-len(batch) :])
    log(
        f"  batch done: {dict(done)}, tokens so far {report.usage['input_tokens']} in / "
        f"{report.usage['output_tokens']} out"
    )


REASON_LINE = re.compile(r"^[\s*\-`]*([a-z0-9_]+)`?\s+-\s+[^-]+?\s+-\s+(.+)$", re.IGNORECASE)


def agent_reasons(view: dict[str, Any]) -> dict[str, str]:
    """The agent's own reason per action, from its last answer ("id - result - reason"): why it did not run one."""
    texts = [s.get("text") or "" for s in view["steps"] if s["kind"] == "assistant"]
    out: dict[str, str] = {}
    for line in (texts[-1] if texts else "").splitlines():
        if match := REASON_LINE.match(line.strip()):
            out[match.group(1)] = match.group(2).strip().replace("`", "")
    return out


def _stopped(view: dict[str, Any]) -> bool:
    """The agent hit its step limit before the end of the list."""
    return any(s["kind"] == "error" and "stopped after" in s.get("text", "") for s in view["steps"][-2:])


def run_batches(
    base_url: str,
    product: str,
    visibility: str | None = None,
    offset: int = 0,
    limit: int | None = None,
    batch_size: int = 10,
    log: Log = print,
    app: App | None = None,
    ids: list[str] | None = None,
) -> BatchReport:
    app = app or App(base_url)
    actions = app.call("GET", f"/api/catalogs/{product}/actions?limit=500")
    chosen = pick_reads(actions, visibility, offset, limit, ids)
    report = BatchReport(product, datetime.now(UTC).isoformat(timespec="seconds"))
    log(f"{len(chosen)} read actions, batches of {batch_size}")
    for start in range(0, len(chosen), batch_size):
        run_batch(app, product, chosen[start : start + batch_size], report, log)
    return report


def load_scenarios(path: Path) -> list[dict[str, Any]]:
    """Write scenarios are data (one file per product), never code: the runner knows no product."""
    return json.loads(path.read_text())["scenarios"]


def _add_usage(report: BatchReport, view: dict[str, Any]) -> None:
    for key in TOKEN_FIELDS:
        report.usage[key] += int((view.get("usage") or {}).get(key) or 0)


def run_scenario(
    app: App, product: str, scenario: dict[str, Any], tag: str, report: BatchReport, log: Log, base: str = ""
) -> None:
    """A fresh agent does one create-change-delete request; the owner's approval is given here (like e2e
    --allow-writes). Every write is checked in the product by the app, a delete by reading the item back (404)."""
    text = scenario["request"].replace("{tag}", tag).replace("{TAG}", tag.upper()).replace("{base}", base or tag)
    view = app.chat(product, text, approve=True, answers=[], log=log)
    report.model = view.get("model") or report.model
    _add_usage(report, view)
    writes = [r for r in app.replays_of(product, view) if r["effect"] != "read" and r["by_fresh_agent"]]
    by_action: dict[str, list[dict[str, Any]]] = {}
    for r in writes:
        by_action.setdefault(r["action_id"], []).append(r)
    chat = view["id"][:8]
    for action_id, runs in by_action.items():
        best = _best(runs)
        report.results.append(
            ActionResult(
                action_id,
                best["visibility"],
                best["status"],
                route=best["route"],
                message=(best.get("verification") or {}).get("message") or best["message"],
                evidence=f"replays/{best['id']}.json",
                chat=chat,
                effect=best["effect"],
            )
        )
    deletes = [r for r in writes if r["effect"] == "delete"]
    if scenario.get("keep"):
        cleanup = f"kept on purpose: sample data, delete later with the same --tag {base or tag}"
    elif deletes and all(r["status"] == "passed" for r in deletes):
        cleanup = "checked: gone (404)"
    elif not deletes and not any(r["endpoint"].startswith("POST ") for r in writes):
        cleanup = "nothing to clean: only changes, no item was created"  # a settings change (PATCH /settings)
    else:
        cleanup = "CHECK BY HAND: a delete did not pass or did not run"
    report.scenarios.append(
        {
            "name": scenario["name"],
            "request": text,
            "writes": {a: _best(runs)["status"] for a, runs in by_action.items()},
            "cleanup": cleanup,
            "chat": chat,
        }
    )
    log(f"  {scenario['name']}: {report.scenarios[-1]['writes']} -> {report.scenarios[-1]['cleanup']}")


def run_scenarios(
    base_url: str, product: str, path: Path, log: Log = print, app: App | None = None, tag: str = ""
) -> BatchReport:
    app = app or App(base_url)
    report = BatchReport(product, datetime.now(UTC).isoformat(timespec="seconds"))
    tag = tag or "replaytest" + datetime.now(UTC).strftime("%m%d%H%M")
    scenarios = load_scenarios(path)
    log(f"{len(scenarios)} write scenarios, test names start with {tag}")
    for number, scenario in enumerate(scenarios, 1):
        run_scenario(app, product, scenario, f"{tag}x{number}", report, log, base=tag)
    return report


def write_report(directory: Path, report: BatchReport) -> Path:
    """One JSON and one Markdown file per run, so runs over parts of the catalog add up."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = report.started_at.replace(":", "").replace("-", "")[:15]
    data = hide(
        {
            "product": report.product,
            "started_at": report.started_at,
            "model": report.model,
            "redacted": True,
            "counts": report.counts(),
            "extra_runs": report.extra_runs,
            "usage": dict(report.usage),
            "results": [r.__dict__ for r in report.results],
            "scenarios": report.scenarios,
        }
    )
    for row, result in zip(data["results"], report.results, strict=True):
        # catalog ids (and the evidence file names made from them) are not secrets; a long one looks like a token
        row["action_id"], row["evidence"] = result.action_id, result.evidence
    (directory / f"{stamp}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    usage = data["usage"]
    lines = [
        f"# Batch replay by fresh agents: {report.product}",
        "",
        f"Run at {report.started_at} on a real account with `{report.model}`, through the app's HTTP API. "
        + (
            "Write scenarios: each is a new chat that knows only the catalog; the owner's approval is given by the "
            "script, and the app checks every write in the product (a delete: the item reads back 404)."
            if report.scenarios
            else "Read actions only; every batch is a new chat that knows only the catalog."
        ),
        "",
        f"Results: {', '.join(f'{k} {v}' for k, v in sorted(data['counts'].items()))} "
        f"(of {len(report.results)}). Other actions run to find ids: {report.extra_runs}.",
        "",
        f"LLM use: {usage.get('calls', 0)} calls, {usage.get('input_tokens', 0)} input tokens "
        f"({usage.get('cached_input_tokens', 0)} cached), {usage.get('output_tokens', 0)} output tokens "
        f"({usage.get('reasoning_tokens', 0)} reasoning).",
        "",
        "| Action | Visibility | Result | Route | Reason / check | Evidence |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {r['action_id']} | {r['visibility']} | {r['status']} | {r['route']} | {_md(r['message'])} | "
        f"{r['evidence']} |"
        for r in data["results"]
    ]
    if data["scenarios"]:
        lines += [
            "",
            "## Write scenarios",
            "",
            "| Scenario | Request | Writes | Cleanup |",
            "| --- | --- | --- | --- |",
        ]
        lines += [
            f"| {sc['name']} | {_md(sc['request'])} | {_md(', '.join(f'{a}: {st}' for a, st in sc['writes'].items()))}"
            f" | {sc['cleanup']} |"
            for sc in data["scenarios"]
        ]
    path = directory / f"{stamp}.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def write_summary(directory: Path, actions: Iterable[Any]) -> Path:
    """One table for the whole catalog: each action's replay status comes from the catalog itself (the same
    source as the README and the UI), so the numbers always agree. The batch runs only add the agent's reason
    and the run name. Results of actions that are no longer in the catalog are left out."""
    catalog = sorted(actions, key=lambda a: a.id)
    known = {a.id for a in catalog}
    latest: dict[str, dict[str, Any]] = {}
    usage: Counter = Counter()
    runs = sorted(p for p in directory.glob("*.json") if p.name != "summary.json")
    for path in runs:
        data = json.loads(path.read_text())
        usage.update(data.get("usage") or {})
        for row in data["results"]:
            latest[row["action_id"]] = {**row, "run": path.stem}
    gone = sorted(set(latest) - known)
    by_kind: dict[str, Counter] = {}
    for action in catalog:
        kind = "read" if action.effect == "read" else "write"
        by_kind.setdefault(f"{kind}, {action.visibility}", Counter())[action.replay.status] += 1
    statuses = ["passed", "unverified", "failed", "not_run"]
    fresh = sum(1 for a in catalog if a.replay.status == "passed" and a.replay.by_fresh_agent)
    lines = [
        "# Replay by fresh agents: summary",
        "",
        f"All {len(catalog)} catalog actions, with the replay status the catalog keeps (the same numbers as the "
        f"README and the UI). {fresh} passed actions were run by a fresh agent. `passed` means the product "
        "answered with data, and for a write that the app read the change back in the product. `not_run` gives "
        "the agent's reason when a batch tried it (most often: the account has no such item, so there is no real "
        f"id to use). Batch runs: {len(runs)} ({', '.join(p.stem for p in runs) or 'none'}).",
        "",
        "| Kind, visibility | " + " | ".join(statuses) + " | total |",
        "| --- | " + " | ".join("---" for _ in statuses) + " | --- |",
    ]
    for kind in sorted(by_kind):
        counts = by_kind[kind]
        lines.append(f"| {kind} | " + " | ".join(str(counts[s]) for s in statuses) + f" | {sum(counts.values())} |")
    total = Counter(a.replay.status for a in catalog)
    lines.append("| **all** | " + " | ".join(f"**{total[s]}**" for s in statuses) + f" | **{len(catalog)}** |")
    lines += [
        "",
        f"LLM use over all batch runs: {usage.get('calls', 0)} calls, {usage.get('input_tokens', 0)} input tokens "
        f"({usage.get('cached_input_tokens', 0)} cached), {usage.get('output_tokens', 0)} output tokens.",
    ]
    if gone:
        lines += ["", f"Left out: {len(gone)} action(s) from older catalog versions ({', '.join(gone)})."]
    lines += [
        "",
        "Actions that were run, or that a batch tried:",
        "",
        "| Action | Visibility | Effect | Result | Fresh agent | Reason / check | Evidence | Batch run |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for action in catalog:
        row = latest.get(action.id)
        replay = action.replay
        if replay.status == "not_run" and not row:
            continue
        same = bool(row) and row["status"] == replay.status
        reason = (row["message"] if same and row.get("message") else replay.note) or ""
        evidence = replay.evidence.removeprefix(f"evidence/{directory.parent.name}/") if replay.evidence else ""
        lines.append(
            f"| {action.id} | {action.visibility} | {action.effect} | {replay.status} | "
            f"{'yes' if replay.by_fresh_agent else 'no'} | {_md(reason)} | {evidence} | {row['run'] if row else ''} |"
        )
    path = directory / "summary.md"
    path.write_text("\n".join(lines) + "\n")
    return path
