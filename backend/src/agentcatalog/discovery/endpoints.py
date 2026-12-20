"""Group captured calls into endpoints (method + host + path template) and turn each
endpoint into a catalog action.

    GET /contacts/123/lists   \
    GET /contacts/456/lists    >  GET /contacts/{contactId}/lists  (one endpoint, 3 samples)
    GET /contacts/789/lists   /

Generic rules only: a path segment is a value (not a name) when it looks like an id
(digits, a UUID, a long hex or mixed token, an email).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from agentcatalog.catalog.model import Action, Parameter, RequestBody, Response, Source
from agentcatalog.discovery.capture import Exchange
from agentcatalog.discovery.schema_infer import add_examples, infer_many, scalar_type

ID_SEGMENT = re.compile(
    r"""^(
        \d+                                                         # 123
      | [0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12} # uuid
      | [0-9a-f]{12,}                                               # mongo id, hashes
      | (?=[A-Za-z_-]*\d)[A-Za-z0-9_-]{10,}                          # tokens with digits
      | [^@/]+@[^@/]+\.[A-Za-z]{2,}                                 # email
    )$""",
    re.IGNORECASE | re.VERBOSE,
)
NOISE_WORD = re.compile(r"^(api|apis|backend|internal|public|rest|service|services|v\d+)$", re.IGNORECASE)
SAFE_EXAMPLE = re.compile(r"^[A-Za-z_.-]{1,40}$")  # words only: no ids, emails or free text
# Web apps often read with POST (a search with a big filter in the body). These words, as the last path
# segment, or a body with only paging and filter fields, mean the call reads: it changes nothing.
READ_WORDS = {"search", "query", "count", "filter", "find", "lookup", "list", "listing", "preview", "stats"}
QUERY_FIELDS = {
    "page", "limit", "offset", "size", "pagesize", "perpage", "cursor", "sort", "sortby", "order", "orderby",
    "startdate", "enddate", "from", "to", "filter", "filters", "q", "query", "search", "searchby", "fields",
    "forcerefresh",
}  # fmt: skip
MAX_SAMPLES = 20


@dataclass
class Endpoint:
    method: str
    base_url: str
    path: str  # template, e.g. /contacts/{contactId}
    samples: list[Exchange] = field(default_factory=list)
    path_values: dict[str, list[str]] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.method} {self.base_url}{self.path}"

    @property
    def sent(self) -> bool:
        return any(s.sent for s in self.samples)

    def query_values(self) -> dict[str, list[str]]:
        values: dict[str, list[str]] = {}
        for sample in self.samples:
            for name, value in sample.query:
                values.setdefault(name, []).append(value)
        return values

    def query_required(self) -> set[str]:
        sets = [{n for n, _ in s.query} for s in self.samples]
        return set.intersection(*sets) if sets else set()

    def request_schema(self) -> dict[str, Any]:
        """The body's shape only, no values (what the LLM sees)."""
        return infer_many([s.request_body for s in self.samples if s.request_body is not None])

    def request_schema_with_examples(self, hide: set[str] = frozenset()) -> dict[str, Any]:
        """The body's shape plus the control values seen (`"action": "CONTACT_DELETE"`): the
        agent cannot guess them. `hide`: the account owner's own words, never examples."""
        bodies = [s.request_body for s in self.samples if s.request_body is not None]
        schema = infer_many(bodies)
        add_examples(schema, bodies, hide)
        return schema

    def response_schema(self) -> dict[str, Any]:
        return infer_many([s.response_body for s in self.samples if s.sent and s.response_body is not None])

    def request_content_type(self) -> str:
        return next((s.request_content_type for s in self.samples if s.request_content_type), "application/json")

    def outline(self) -> dict[str, Any]:
        """A short, value-free view of the endpoint for the LLM."""
        request, response = self.request_schema(), self.response_schema()
        return {
            "method": self.method,
            "url": f"{self.base_url}{self.path}",
            "query": sorted(self.query_values()),
            "request_fields": sorted(request.get("properties", {}))[:30],
            "response_type": response.get("type"),
            "response_fields": _top_fields(response)[:30],
            "calls_seen": len(self.samples),
        }


def _top_fields(schema: dict[str, Any]) -> list[str]:
    if "properties" in schema:
        return sorted(schema["properties"])
    return sorted(schema.get("items", {}).get("properties", {}))


def _camel(word: str) -> str:
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", word) if p]
    return "".join([parts[0].lower(), *(p.capitalize() for p in parts[1:])]) if parts else ""


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def infer_effect(method: str, path: str, body_fields: set[str] | frozenset[str] = frozenset()) -> str:
    """read / write / delete from the call itself. A POST is a read when its last path word is a read word
    (`/segment/count`, `/contacts/search`) or when its body has only paging and filter fields."""
    method = method.upper()
    if method in ("GET", "HEAD"):
        return "read"
    if method == "DELETE":
        return "delete"
    if method == "POST":
        last = next((w for w in reversed(path.lower().split("/")) if w and not w.startswith("{")), "")
        if set(re.split(r"[^a-z0-9]+", last)) & READ_WORDS:
            return "read"
        fields = {re.sub(r"[^a-z0-9]", "", f.lower()) for f in body_fields}
        if fields and fields <= QUERY_FIELDS:
            return "read"
    return "write"


def template(path: str) -> tuple[str, list[tuple[str, str]]]:
    """'/contacts/123/lists' -> ('/contacts/{contactId}/lists', [('contactId', '123')])"""
    out, params = [], []
    for segment in path.split("/"):
        if segment and ID_SEGMENT.match(segment):
            previous = out[-1] if out and not out[-1].startswith("{") else ""
            name = f"{_camel(_singular(previous))}Id" if _camel(previous) else "id"
            taken = {n for n, _ in params}
            base, n = name, 2
            while name in taken:
                name, n = f"{base}{n}", n + 1
            params.append((name, segment))
            out.append(f"{{{name}}}")
        else:
            out.append(segment)
    return "/".join(out) or "/", params


def group(exchanges: list[Exchange]) -> list[Endpoint]:
    endpoints: dict[str, Endpoint] = {}
    for exchange in exchanges:
        parts = urlsplit(exchange.url)
        path, params = template(parts.path or "/")
        endpoint = Endpoint(exchange.method, f"{parts.scheme}://{parts.netloc}", path)
        endpoint = endpoints.setdefault(endpoint.key, endpoint)
        if len(endpoint.samples) < MAX_SAMPLES:
            endpoint.samples.append(exchange)
            for name, value in params:
                endpoint.path_values.setdefault(name, []).append(value)
    return sorted(endpoints.values(), key=lambda e: e.key)


# -- naming without an LLM ------------------------------------------------------------


def path_words(endpoint: Endpoint) -> list[str]:
    return [s for s in endpoint.path.split("/") if s and not s.startswith("{") and not NOISE_WORD.match(s)]


def heuristic_id(endpoint: Endpoint) -> str:
    """GET /contacts -> list_contacts, GET /contacts/{id} -> get_contact, POST -> create_..."""
    words = path_words(endpoint)[-3:] or [urlsplit(endpoint.base_url).hostname or "root"]
    ends_with_param = endpoint.path.rstrip("/").endswith("}")
    returns_list = endpoint.response_schema().get("type") == "array"
    verb = {"POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}.get(endpoint.method)
    if verb is None:
        verb = "get" if ends_with_param or not returns_list else "list"
    if ends_with_param or verb in ("create", "update", "delete"):
        words[-1] = _singular(words[-1])
    return snake(f"{verb}_{'_'.join(words)}")


def snake(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:80] or "action"


def unique_ids(ids: list[str], endpoints: list[Endpoint]) -> list[str]:
    """Same id for two endpoints (same path on two hosts): add the host's first label."""
    out: list[str] = []
    for action_id, endpoint in zip(ids, endpoints, strict=True):
        if action_id in out or ids.count(action_id) > 1:
            label = snake((urlsplit(endpoint.base_url).hostname or "").split(".")[0])
            action_id = f"{action_id}_{label}" if label else action_id
        base, n = action_id, 2
        while action_id in out:
            action_id, n = f"{base}_{n}", n + 1
        out.append(action_id)
    return out


# -- endpoint -> action ---------------------------------------------------------------


def _parameters(endpoint: Endpoint) -> list[Parameter]:
    params = [
        Parameter(name=name, location="path", required=True, schema={"type": scalar_type(values)})
        for name, values in endpoint.path_values.items()
    ]
    required = endpoint.query_required()
    for name, values in sorted(endpoint.query_values().items()):
        schema: dict[str, Any] = {"type": scalar_type(values)}
        examples = sorted({v for v in values if SAFE_EXAMPLE.match(v)})
        if schema["type"] == "string" and examples:
            schema["examples"] = examples[:5]
        params.append(Parameter(name=name, location="query", required=name in required, schema=schema))
    return params


def _replay_headers(endpoint: Endpoint) -> list[str]:
    """Header names (never values) the web app sends that a replay may need."""
    names: set[str] = set()
    for sample in endpoint.samples:
        names |= {n for n in sample.request_headers if n.startswith("x-") or "csrf" in n or "token" in n}
    return sorted(names)


def to_action(
    endpoint: Endpoint,
    action_id: str,
    name: str,
    description: str,
    category: str,
    evidence_ref: str,
    same_as: str | None = None,
    hide: set[str] = frozenset(),
) -> Action:
    request_schema = endpoint.request_schema_with_examples(hide)
    response_schema = endpoint.response_schema()
    hints: dict[str, Any] = {
        "calls_seen": len(endpoint.samples),
        "sent_during_capture": endpoint.sent,
        "headers_seen": _replay_headers(endpoint),
    }
    if same_as:
        hints["same_as"] = same_as
    return Action(
        id=action_id,
        name=name,
        description=description,
        category=category,
        visibility="private",
        effect=infer_effect(endpoint.method, endpoint.path, set(request_schema.get("properties", {}))),
        method=endpoint.method,
        base_url=endpoint.base_url,
        path=endpoint.path,
        auth=["session"],
        parameters=_parameters(endpoint),
        request_body=RequestBody(
            required=True,
            content_type=endpoint.request_content_type(),
            content={endpoint.request_content_type(): request_schema},
        )
        if request_schema
        else None,
        responses={"200": Response(description="seen in the web app", content={"application/json": response_schema})}
        if response_schema
        else {},
        sources=[Source(kind="capture", ref=evidence_ref)],
        replay_hints=hints,
    )
