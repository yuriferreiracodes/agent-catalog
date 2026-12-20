"""Turn a verification `Report` into JSON (API, dashboard) and Markdown (committed with
the catalog, easy to read in a PR)."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from typing import Any

from agentcatalog.catalog.model import Action
from agentcatalog.verify.openapi_diff import Report

MAX_LISTED = 200


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def to_dict(report: Report, actions: list[Action], sources: list[str]) -> dict[str, Any]:
    return {
        "ok": report.ok,
        "summary": {
            "official_operations": report.official_ops,
            "catalog_public_actions": report.catalog_public_ops,
            "matched": report.matched_ops,
            "exact": report.exact_ops,
            "missing": len(report.missing),
            "extra": len(report.extra),
            "mismatches": len(report.mismatches),
            "duplicate_errors": len(report.duplicate_errors),
            "coverage_percent": _pct(report.exact_ops, report.official_ops),
        },
        "by_category": {
            name: {**asdict(c), "coverage_percent": _pct(c.exact, c.official)}
            for name, c in sorted(report.by_category.items())
        },
        "catalog": {
            "actions": len(actions),
            "by_visibility": dict(Counter(a.visibility for a in actions)),
            "by_replay_status": dict(Counter(a.replay.status for a in actions)),
        },
        "checked": report.checked,
        "missing": report.missing,
        "extra": report.extra,
        "mismatches": [asdict(m) for m in report.mismatches],
        "duplicates": [{**asdict(d), "error": d.is_error} for d in report.duplicates],
        "official_repeats": report.official_repeats,
        "sources": sources,
    }


def render_markdown(data: dict[str, Any]) -> str:
    s = data["summary"]
    lines = [
        "# Catalog verification",
        "",
        f"**Result: {'PASS' if data['ok'] else 'FAIL'}**. "
        f"Coverage: **{s['coverage_percent']}%** of the official operations are in the catalog with no difference.",
        "",
        "## Summary",
        "",
        f"- Official specs: {len(data['sources'])} documents, {s['official_operations']} operations",
        f"- Catalog public/both actions: {s['catalog_public_actions']}",
        f"- Matched operations: {s['matched']} (exact: {s['exact']})",
        f"- Missing from catalog: {s['missing']}",
        f"- Extra in catalog (not in official spec): {s['extra']}",
        f"- Field/schema mismatches: {s['mismatches']}",
        f"- Duplicate actions (errors): {s['duplicate_errors']}",
        "",
        "## Coverage by category",
        "",
        "| Category | Official | Matched | Exact | Missing | Coverage |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        *[
            f"| {name} | {c['official']} | {c['matched']} | {c['exact']} | {c['missing']} | {c['coverage_percent']}% |"
            for name, c in data["by_category"].items()
        ],
        "",
        "## Catalog",
        "",
        f"- Actions: {data['catalog']['actions']}",
        f"- By visibility: {_inline(data['catalog']['by_visibility'])}",
        f"- By replay status: {_inline(data['catalog']['by_replay_status'])}",
        "",
        "## What was compared",
        "",
        *[f"- {k}: {v}" for k, v in sorted(data["checked"].items())],
        "",
        "## Sources",
        "",
        *[f"- {src}" for src in data["sources"]],
    ]
    if data["missing"]:
        lines += ["", "## Missing", "", *[f"- {m}" for m in data["missing"][:MAX_LISTED]]]
    if data["extra"]:
        lines += ["", "## Extra", "", *[f"- {m}" for m in data["extra"][:MAX_LISTED]]]
    if data["duplicates"]:
        lines += ["", "## Duplicates", ""]
        lines += [
            f"- {'**error**' if d['error'] else 'warning'} {d['kind']} `{d['key']}`: {', '.join(d['action_ids'])}"
            for d in data["duplicates"][:MAX_LISTED]
        ]
    if data["official_repeats"]:
        lines += ["", f"## Declared in more than one official spec (info, {len(data['official_repeats'])})", ""]
        lines += [f"- {m}" for m in data["official_repeats"][:MAX_LISTED]]
    if data["mismatches"]:
        lines += ["", f"## Mismatches (first {MAX_LISTED})", ""]
        lines += [f"- `{m['action']}` {m['where']}: {m['detail']}" for m in data["mismatches"][:MAX_LISTED]]
    return "\n".join(lines) + "\n"


def _inline(counts: dict[str, int]) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none"
