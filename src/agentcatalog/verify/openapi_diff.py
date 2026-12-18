"""Check the catalog on disk against the official OpenAPI spec, action by action and
schema by schema.

Independence from the extractor matters, otherwise the check only proves the code
agrees with itself:

* the official spec is fetched again here, not reused from discovery;
* the catalog is read back from the JSON files on disk (what the agent really gets);
* the official side is NOT pre-inlined. `$ref`s are followed lazily while walking,
  with a different algorithm than the extractor's inliner, so an inlining bug shows
  up as a mismatch instead of being copied to both sides.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin

import httpx

from agentcatalog.catalog.model import Action
from agentcatalog.discovery.spec_finder import USER_AGENT, parse_spec

HTTP_METHODS = ("get", "post", "put", "patch", "delete")
MAX_DEPTH = 40


@dataclass
class Mismatch:
    action: str
    where: str
    detail: str


@dataclass
class Report:
    official_ops: int = 0
    catalog_public_ops: int = 0
    matched_ops: int = 0
    missing: list[str] = field(default_factory=list)  # in spec, not in catalog
    extra: list[str] = field(default_factory=list)  # public in catalog, not in spec
    mismatches: list[Mismatch] = field(default_factory=list)
    checked: dict[str, int] = field(default_factory=dict)  # what was compared, for the write-up

    @property
    def ok(self) -> bool:
        return not (self.missing or self.extra or self.mismatches)


def fetch_official(urls: list[str]) -> list[tuple[str, dict[str, Any]]]:
    """Fetch spec documents. A URL that serves an HTML index of specs is expanded."""
    out: list[tuple[str, dict[str, Any]]] = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60) as client:
        for url in urls:
            resp = client.get(url)
            resp.raise_for_status()
            doc = parse_spec(resp.text)
            if doc is not None:
                out.append((str(resp.url), doc))
                continue
            for href in re.findall(r"""href=["']([^"']+\.(?:json|ya?ml))["']""", resp.text):
                sub = client.get(urljoin(str(resp.url), href))
                sub.raise_for_status()
                doc = parse_spec(sub.text)
                if doc is not None:
                    out.append((str(sub.url), doc))
    return out


class Walker:
    """Structural comparison of a catalog schema (already inlined) with an official
    schema (raw, with $refs)."""

    def __init__(self, document: dict[str, Any]):
        self.document = document

    def _lookup(self, ref: str) -> Any:
        node: Any = self.document
        for part in ref.lstrip("#/").split("/"):
            node = node[part.replace("~1", "/").replace("~0", "~")]
        return node

    def compare(self, ours: Any, theirs: Any, where: str, refs: tuple[str, ...] = ()) -> list[str]:
        if len(refs) > MAX_DEPTH:
            return [f"{where}: too deep"]
        if isinstance(theirs, dict) and isinstance(theirs.get("$ref"), str):
            ref = theirs["$ref"]
            siblings = {k: v for k, v in theirs.items() if k != "$ref"}
            if isinstance(ours, dict) and ours.get("$recursive") == ref:
                ours_rest = {k: v for k, v in ours.items() if k != "$recursive"}
                return self.compare(ours_rest, siblings, where, refs)
            if ref in refs:
                return [f"{where}: official schema recurses through {ref} but catalog has no $recursive marker"]
            resolved = self._lookup(ref)
            if siblings and isinstance(resolved, dict):
                resolved = {**resolved, **siblings}
            return self.compare(ours, resolved, where, refs + (ref,))
        if isinstance(theirs, dict):
            if not isinstance(ours, dict):
                return [f"{where}: expected object, catalog has {type(ours).__name__}"]
            problems = []
            for key in sorted(set(theirs) - set(ours)):
                problems.append(f"{where}: catalog is missing key '{key}'")
            for key in sorted(set(ours) - set(theirs)):
                problems.append(f"{where}: catalog has extra key '{key}'")
            for key in sorted(set(ours) & set(theirs)):
                problems += self.compare(ours[key], theirs[key], f"{where}.{key}", refs)
            return problems
        if isinstance(theirs, list):
            if not isinstance(ours, list) or len(ours) != len(theirs):
                return [f"{where}: list differs (catalog {ours!r:.80} vs official {theirs!r:.80})"]
            problems = []
            for i, (a, b) in enumerate(zip(ours, theirs, strict=True)):
                problems += self.compare(a, b, f"{where}[{i}]", refs)
            return problems
        if ours != theirs:
            return [f"{where}: catalog {ours!r:.80} != official {theirs!r:.80}"]
        return []

    def deref(self, node: Any) -> Any:
        """Resolve a top-level $ref only (parameter / requestBody / response objects)."""
        while isinstance(node, dict) and isinstance(node.get("$ref"), str):
            siblings = {k: v for k, v in node.items() if k != "$ref"}
            node = {**self._lookup(node["$ref"]), **siblings}
        return node


def _compare_operation(action: Action, op: dict[str, Any], path_item: dict[str, Any], walker: Walker,
                       document: dict[str, Any], report: Report) -> None:
    def bad(where: str, detail: str) -> None:
        report.mismatches.append(Mismatch(action.id, where, detail))

    def count(what: str) -> None:
        report.checked[what] = report.checked.get(what, 0) + 1

    # identity / metadata
    count("operations")
    if action.name != (op.get("summary") or f"{action.method} {action.path}"):
        bad("summary", f"{action.name!r} != {op.get('summary')!r}")
    if action.description != op.get("description", ""):
        bad("description", "differs")
    if action.category != (op.get("tags") or ["general"])[0]:
        bad("tags", f"{action.category!r} != {op.get('tags')!r}")
    if action.deprecated != bool(op.get("deprecated", False)):
        bad("deprecated", f"{action.deprecated} != {op.get('deprecated')}")
    op_ids = {s.operation_id for s in action.sources if s.kind == "openapi"}
    if op.get("operationId") and op["operationId"] not in op_ids:
        bad("operationId", f"{op['operationId']} not in {op_ids}")
    security = op.get("security", document.get("security"))
    expected_auth = (
        sorted({k for req in security for k in req})
        if security
        else list(document.get("components", {}).get("securitySchemes", {}))
    )
    if sorted(action.auth) != sorted(expected_auth):
        bad("security", f"{action.auth} != {expected_auth}")

    # parameters
    official_params: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in path_item.get("parameters", []) + op.get("parameters", []):
        p = walker.deref(raw)
        official_params[(p["name"], p["in"])] = p
    ours = {(p.name, p.location): p for p in action.parameters}
    for key in official_params.keys() - ours.keys():
        bad("parameters", f"missing parameter {key[1]}:{key[0]}")
    for key in ours.keys() - official_params.keys():
        bad("parameters", f"extra parameter {key[1]}:{key[0]}")
    for key in ours.keys() & official_params.keys():
        count("parameters")
        theirs, mine = official_params[key], ours[key]
        if mine.required != bool(theirs.get("required", key[1] == "path")):
            bad(f"parameters.{key[0]}.required", f"{mine.required} != {theirs.get('required')}")
        if mine.description != theirs.get("description", ""):
            bad(f"parameters.{key[0]}.description", "differs")
        for problem in walker.compare(mine.schema_, theirs.get("schema", {}), f"parameters.{key[0]}.schema"):
            bad("schema", problem)

    # request body
    official_body = walker.deref(op["requestBody"]) if "requestBody" in op else None
    if (official_body is None) != (action.request_body is None):
        bad("requestBody", f"presence differs (catalog {action.request_body is not None})")
    elif official_body is not None and action.request_body is not None:
        count("request_bodies")
        rb = action.request_body
        if rb.required != bool(official_body.get("required", False)):
            bad("requestBody.required", f"{rb.required} != {official_body.get('required')}")
        if rb.description != official_body.get("description", ""):
            bad("requestBody.description", "differs")
        official_content = official_body.get("content", {})
        if set(rb.content) != set(official_content):
            bad("requestBody.content", f"media types {sorted(rb.content)} != {sorted(official_content)}")
        for media in set(rb.content) & set(official_content):
            count("request_schemas")
            for problem in walker.compare(rb.content[media], official_content[media].get("schema", {}),
                                          f"requestBody[{media}]"):
                bad("schema", problem)

    # responses
    official_responses = {str(k): walker.deref(v) for k, v in op.get("responses", {}).items()}
    if set(action.responses) != set(official_responses):
        bad("responses", f"status codes {sorted(action.responses)} != {sorted(official_responses)}")
    for status in set(action.responses) & set(official_responses):
        count("responses")
        mine, theirs = action.responses[status], official_responses[status]
        if mine.description != theirs.get("description", ""):
            bad(f"responses.{status}.description", "differs")
        official_content = theirs.get("content", {}) or {}
        if set(mine.content) != set(official_content):
            bad(f"responses.{status}.content", f"{sorted(mine.content)} != {sorted(official_content)}")
        for media in set(mine.content) & set(official_content):
            count("response_schemas")
            for problem in walker.compare(mine.content[media], official_content[media].get("schema", {}),
                                          f"responses.{status}[{media}]"):
                bad("schema", problem)


def verify(actions: list[Action], official: list[tuple[str, dict[str, Any]]]) -> Report:
    report = Report()
    public = {(a.method, a.path): a for a in actions if a.visibility in ("public", "both")}
    report.catalog_public_ops = len(public)
    seen: set[tuple[str, str]] = set()
    for _url, document in official:
        walker = Walker(document)
        for path, path_item in document.get("paths", {}).items():
            path_item = walker.deref(path_item)
            for method in HTTP_METHODS:
                if method not in path_item:
                    continue
                key = (method.upper(), path)
                if key in seen:
                    continue
                seen.add(key)
                report.official_ops += 1
                action = public.get(key)
                if action is None:
                    report.missing.append(f"{key[0]} {key[1]}")
                    continue
                report.matched_ops += 1
                _compare_operation(action, path_item[method], path_item, walker, document, report)
    report.extra = sorted(f"{m} {p}" for (m, p) in public.keys() - seen)
    return report


def render_markdown(report: Report, sources: list[str]) -> str:
    lines = [
        "# Public catalog vs official OpenAPI",
        "",
        f"- Official specs: {len(sources)} documents, {report.official_ops} operations",
        f"- Catalog public/both actions: {report.catalog_public_ops}",
        f"- Matched operations: {report.matched_ops}",
        f"- Missing from catalog: {len(report.missing)}",
        f"- Extra in catalog (not in official spec): {len(report.extra)}",
        f"- Field/schema mismatches: {len(report.mismatches)}",
        f"- **Result: {'PASS' if report.ok else 'FAIL'}**",
        "",
        "## What was compared",
        "",
        *[f"- {k}: {v}" for k, v in sorted(report.checked.items())],
        "",
        "## Sources",
        "",
        *[f"- {s}" for s in sources],
    ]
    if report.missing:
        lines += ["", "## Missing", "", *[f"- {m}" for m in report.missing]]
    if report.extra:
        lines += ["", "## Extra", "", *[f"- {m}" for m in report.extra]]
    if report.mismatches:
        lines += ["", "## Mismatches (first 200)", ""]
        lines += [f"- `{m.action}` {m.where}: {m.detail}" for m in report.mismatches[:200]]
    return "\n".join(lines) + "\n"
