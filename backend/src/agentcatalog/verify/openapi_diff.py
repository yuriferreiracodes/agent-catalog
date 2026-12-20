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
from agentcatalog.discovery.url_guard import guarded_client
from agentcatalog.verify.duplicates import Duplicate, find_duplicates
from agentcatalog.verify.swagger2 import as_v3, is_v2, same_ref

HTTP_METHODS = ("get", "post", "put", "patch", "delete")
MAX_DEPTH = 40


@dataclass
class Mismatch:
    action: str
    where: str
    detail: str


@dataclass
class CategoryCoverage:
    """Coverage of one area of the API (the first OpenAPI tag of each operation)."""

    official: int = 0
    matched: int = 0
    exact: int = 0  # matched with no field or schema difference
    missing: int = 0


@dataclass
class Report:
    official_ops: int = 0
    catalog_public_ops: int = 0
    matched_ops: int = 0
    missing: list[str] = field(default_factory=list)  # in spec, not in catalog
    extra: list[str] = field(default_factory=list)  # public in catalog, not in spec
    mismatches: list[Mismatch] = field(default_factory=list)
    checked: dict[str, int] = field(default_factory=dict)  # what was compared, for the write-up
    duplicates: list[Duplicate] = field(default_factory=list)
    # the same operation declared in two official documents (info, not an error)
    official_repeats: list[str] = field(default_factory=list)
    by_category: dict[str, CategoryCoverage] = field(default_factory=dict)

    @property
    def duplicate_errors(self) -> list[Duplicate]:
        return [d for d in self.duplicates if d.is_error]

    @property
    def exact_ops(self) -> int:
        return sum(c.exact for c in self.by_category.values())

    @property
    def coverage(self) -> float:
        """Share of official operations that are in the catalog with no difference."""
        return self.exact_ops / self.official_ops if self.official_ops else 0.0

    @property
    def ok(self) -> bool:
        return not (self.missing or self.extra or self.mismatches or self.duplicate_errors)


def fetch_official(urls: list[str], client: httpx.Client | None = None) -> list[tuple[str, dict[str, Any]]]:
    """Fetch spec documents. A URL that serves an HTML index of specs is expanded.
    The URLs may come from users (catalog metadata), so the client only calls public addresses."""
    out: list[tuple[str, dict[str, Any]]] = []
    with client or guarded_client(USER_AGENT, timeout=60) as client:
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
            if isinstance(ours, dict) and same_ref(str(ours.get("$recursive") or ""), ref):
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
        if ours != theirs or isinstance(ours, bool) != isinstance(theirs, bool):  # in Python, True == 1
            return [f"{where}: catalog {ours!r:.80} != official {theirs!r:.80}"]
        return []

    def deref(self, node: Any) -> Any:
        """Resolve a top-level $ref only (parameter / requestBody / response objects)."""
        while isinstance(node, dict) and isinstance(node.get("$ref"), str):
            siblings = {k: v for k, v in node.items() if k != "$ref"}
            node = {**self._lookup(node["$ref"]), **siblings}
        return node


class OperationCheck:
    """Compares one catalog action with one official operation. Each part of the
    operation has its own method; problems are added to the shared report."""

    def __init__(
        self,
        action: Action,
        op: dict[str, Any],
        path_item: dict[str, Any],
        walker: Walker,
        document: dict[str, Any],
        report: Report,
        url: str = "",
    ):
        self.action, self.op, self.path_item = action, op, path_item
        self.walker, self.document, self.report = walker, document, report
        self.url = url  # where the document was downloaded: a relative server URL is relative to it

    def run(self) -> None:
        self.metadata()
        self.servers()
        self.parameters()
        self.request_body()
        self.responses()

    def bad(self, where: str, detail: str) -> None:
        self.report.mismatches.append(Mismatch(self.action.id, where, detail))

    def count(self, what: str) -> None:
        self.report.checked[what] = self.report.checked.get(what, 0) + 1

    def schema(self, ours: Any, theirs: Any, where: str) -> None:
        for problem in self.walker.compare(ours, theirs, where):
            self.bad("schema", problem)

    def content(self, where: str, ours: dict[str, Any], theirs: dict[str, Any], counter: str) -> None:
        """Media types and the schema of each one (used by request body and responses)."""
        if set(ours) != set(theirs):
            self.bad(f"{where}.content", f"media types {sorted(ours)} != {sorted(theirs)}")
        for media in set(ours) & set(theirs):
            self.count(counter)
            self.schema(ours[media], theirs[media].get("schema", {}), f"{where}[{media}]")

    def metadata(self) -> None:
        action, op = self.action, self.op
        self.count("operations")
        if action.name != (op.get("summary") or f"{action.method} {action.path}"):
            self.bad("summary", f"{action.name!r} != {op.get('summary')!r}")
        if action.description != op.get("description", ""):
            self.bad("description", "differs")
        if action.category != (op.get("tags") or ["general"])[0]:
            self.bad("tags", f"{action.category!r} != {op.get('tags')!r}")
        if action.deprecated != bool(op.get("deprecated", False)):
            self.bad("deprecated", f"{action.deprecated} != {op.get('deprecated')}")
        op_ids = {s.operation_id for s in action.sources if s.kind == "openapi"}
        if op.get("operationId") and op["operationId"] not in op_ids:
            self.bad("operationId", f"{op['operationId']} not in {op_ids}")
        security = op.get("security", self.document.get("security"))
        expected_auth = (
            sorted({k for req in security for k in req})
            if security
            else list(self.document.get("components", {}).get("securitySchemes", {}))
        )
        if sorted(action.auth) != sorted(expected_auth):
            self.bad("security", f"{action.auth} != {expected_auth}")

    def servers(self) -> None:
        """The action calls one of the URLs the spec gives (operation, path or document servers, first level that
        has any), with the default value of each `{variable}`."""
        servers = self.op.get("servers") or self.path_item.get("servers") or self.document.get("servers") or []
        allowed = set()
        for server in servers:
            url = str(server.get("url", ""))
            for name, variable in (server.get("variables") or {}).items():
                url = url.replace("{" + name + "}", str(variable.get("default", "")))
            allowed.add(urljoin(self.url, url).rstrip("/"))
        if allowed and self.action.base_url.rstrip("/") not in allowed:
            self.bad("servers", f"{self.action.base_url} not in {sorted(allowed)}")

    def parameters(self) -> None:
        official: dict[tuple[str, str], dict[str, Any]] = {}
        for raw in self.path_item.get("parameters", []) + self.op.get("parameters", []):
            param = self.walker.deref(raw)
            official[(param["name"], param["in"])] = param
        ours = {(p.name, p.location): p for p in self.action.parameters}
        for name, location in official.keys() - ours.keys():
            self.bad("parameters", f"missing parameter {location}:{name}")
        for name, location in ours.keys() - official.keys():
            self.bad("parameters", f"extra parameter {location}:{name}")
        for key in ours.keys() & official.keys():
            self.count("parameters")
            theirs, mine = official[key], ours[key]
            name = key[0]
            if mine.required != bool(theirs.get("required", key[1] == "path")):
                self.bad(f"parameters.{name}.required", f"{mine.required} != {theirs.get('required')}")
            if mine.description != theirs.get("description", ""):
                self.bad(f"parameters.{name}.description", "differs")
            self.schema(mine.schema_, theirs.get("schema", {}), f"parameters.{name}.schema")

    def request_body(self) -> None:
        official = self.walker.deref(self.op["requestBody"]) if "requestBody" in self.op else None
        ours = self.action.request_body
        if (official is None) != (ours is None):
            self.bad("requestBody", f"presence differs (catalog {ours is not None})")
            return
        if official is None or ours is None:
            return
        self.count("request_bodies")
        if ours.required != bool(official.get("required", False)):
            self.bad("requestBody.required", f"{ours.required} != {official.get('required')}")
        if ours.description != official.get("description", ""):
            self.bad("requestBody.description", "differs")
        if official.get("content") and ours.content_type not in official["content"]:
            self.bad("requestBody.content_type", f"{ours.content_type} not in {sorted(official['content'])}")
        self.content("requestBody", ours.content, official.get("content", {}), "request_schemas")

    def responses(self) -> None:
        official = {str(k): self.walker.deref(v) for k, v in self.op.get("responses", {}).items()}
        ours = self.action.responses
        if set(ours) != set(official):
            self.bad("responses", f"status codes {sorted(ours)} != {sorted(official)}")
        for status in set(ours) & set(official):
            self.count("responses")
            if ours[status].description != official[status].get("description", ""):
                self.bad(f"responses.{status}.description", "differs")
            self.content(
                f"responses.{status}", ours[status].content, official[status].get("content") or {}, "response_schemas"
            )


def _spec_of(action: Action) -> str | None:
    """The spec the action was taken from: its first OpenAPI source."""
    return next((s.ref for s in action.sources if s.kind == "openapi"), None)


def verify(actions: list[Action], official: list[tuple[str, dict[str, Any]]]) -> Report:
    """Every operation of every official document, against the catalog. An operation declared in more than one
    document (a product may publish two specs) is compared with the document its action names as its source,
    so each action is checked against the spec it was copied from; the other declarations are listed as info."""
    report = Report(duplicates=find_duplicates(actions))
    public = {(a.method, a.path): a for a in actions if a.visibility in ("public", "both")}
    report.catalog_public_ops = len(public)
    declared: dict[tuple[str, str], list[tuple[str, Walker, dict[str, Any], dict[str, Any], dict[str, Any]]]] = {}
    for url, document in official:
        if is_v2(document):  # Swagger 2.0: shown in OpenAPI 3 places by the verifier's own reading
            document = as_v3(document)
        walker = Walker(document)
        for path, path_item in document.get("paths", {}).items():
            path_item = walker.deref(path_item)
            for method in HTTP_METHODS:
                if method in path_item:
                    declared.setdefault((method.upper(), path), []).append(
                        (url, walker, document, path_item, path_item[method])
                    )
    for key, places in declared.items():
        action = public.get(key)
        source = _spec_of(action) if action else None
        url, walker, document, path_item, op = next((p for p in places if p[0] == source), places[0])
        report.official_repeats += [f"{key[0]} {key[1]} (also in {other[0]})" for other in places if other[0] != url]
        category = report.by_category.setdefault((op.get("tags") or ["general"])[0], CategoryCoverage())
        category.official += 1
        report.official_ops += 1
        if action is None:
            report.missing.append(f"{key[0]} {key[1]}")
            category.missing += 1
            continue
        report.matched_ops += 1
        category.matched += 1
        before = len(report.mismatches)
        OperationCheck(action, op, path_item, walker, document, report, url).run()
        category.exact += len(report.mismatches) == before
    report.extra = sorted(f"{m} {p}" for (m, p) in public.keys() - declared.keys())
    return report
