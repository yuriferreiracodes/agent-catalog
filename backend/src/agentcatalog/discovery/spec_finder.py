"""Find machine-readable API descriptions (OpenAPI / Swagger) for an unfamiliar product.

Nothing here is Brevo-specific. Starting from the product's marketing URL we:

1. build candidate "developer roots": links on the homepage that look like API docs,
   plus the usual subdomains (developers., developer., docs., api.);
2. on each root, read `llms.txt` (more and more docs sites publish one), the root page,
   and a short list of well-known spec paths;
3. follow anything that looks like a spec. An HTML page that only lists specs (an
   "API index") is followed one level deep;
4. keep only documents that actually parse as OpenAPI 3.x / Swagger 2.0.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
import yaml

from agentcatalog.discovery.url_guard import BlockedURL, UnresolvableHost, guarded_client

Emit = Callable[..., None]

USER_AGENT = "agentcatalog-discovery/0.1 (+api catalog builder)"
DOC_SUBDOMAINS = ("developers", "developer", "docs", "api", "dev")
WELL_KNOWN = (
    "/openapi.json",
    "/openapi.yaml",
    "/swagger.json",
    "/swagger.yaml",
    "/api-docs",
    "/v3/api-docs",
    "/.well-known/openapi.json",
)
HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
SPEC_HINT = re.compile(r"(openapi|swagger|api-docs)", re.I)
DOC_HINT = re.compile(r"(developer|/docs?\b|/api\b|api[-.]reference|/reference)", re.I)
URL_IN_TEXT = re.compile(r"https?://[^\s)\"'<>]+")
HREF = re.compile(r"""href=["']([^"'#]+)["']""", re.I)


@dataclass
class FoundSpec:
    url: str
    document: dict[str, Any]
    found_via: str
    index_url: str | None = None  # the HTML page that listed this spec, if any

    @property
    def version(self) -> str:
        return str(self.document.get("openapi") or self.document.get("swagger") or "?")

    @property
    def fingerprint(self) -> tuple:
        """Same API served twice (e.g. .json and .yaml) -> same fingerprint."""
        info = self.document.get("info", {})
        ops = sorted((m, p) for p, item in self.document.get("paths", {}).items() for m in item if m in HTTP_METHODS)
        return (info.get("title"), info.get("version"), tuple(ops))

    @property
    def operation_count(self) -> int:
        return sum(1 for item in self.document.get("paths", {}).values() for m in item if m in HTTP_METHODS)


@dataclass
class DiscoveryResult:
    roots: list[str] = field(default_factory=list)
    specs: list[FoundSpec] = field(default_factory=list)
    llms_txt: dict[str, str] = field(default_factory=dict)


def noop(*_: Any, **__: Any) -> None:
    pass


def registrable_domain(url: str) -> str:
    host = urlparse(url if "://" in url else f"https://{url}").hostname or url
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


class _SpecYamlLoader(yaml.SafeLoader):
    """SafeLoader that keeps dates and times as strings.

    Plain YAML turns `example: 2023-10-06` into a datetime object. OpenAPI documents
    are JSON-compatible, so such values must stay strings (and datetimes cannot be
    stored as JSON or hashed later)."""


_SpecYamlLoader.yaml_implicit_resolvers = {
    first: [(tag, regex) for tag, regex in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def parse_spec(text: str) -> dict[str, Any] | None:
    try:
        doc = json.loads(text)
    except ValueError:
        try:
            doc = yaml.load(text, Loader=_SpecYamlLoader)  # noqa: S506 - SafeLoader subclass
        except yaml.YAMLError:
            return None
    if isinstance(doc, dict) and ("openapi" in doc or "swagger" in doc) and "paths" in doc:
        return doc
    return None


class SpecFinder:
    """Use as a context manager so the HTTP client is closed: `with SpecFinder() as f: ...`"""

    def __init__(self, client: httpx.Client | None = None, emit: Emit = noop, max_fetches: int = 80):
        self._owns_client = client is None
        # the default client refuses non-public addresses on every request (see url_guard)
        self.client = client or guarded_client(USER_AGENT)
        self.emit = emit
        self.max_fetches = max_fetches
        self._fetched: dict[str, httpx.Response | None] = {}
        self._bad_hosts: set[str] = set()  # blocked or not resolvable: report once, then skip

    def __enter__(self) -> SpecFinder:
        return self

    def __exit__(self, *_: object) -> None:
        if self._owns_client:
            self.client.close()

    def _get(self, url: str) -> httpx.Response | None:
        if url in self._fetched:
            return self._fetched[url]
        if len(self._fetched) >= self.max_fetches:
            return None
        host = urlparse(url).hostname or ""
        if host in self._bad_hosts:
            return None
        try:
            resp = self.client.get(url)
        except UnresolvableHost as exc:
            self._bad_hosts.add(host)
            self.emit("fetch_error", str(exc))
            resp = None
        except BlockedURL as exc:
            self._bad_hosts.add(host)
            self.emit("blocked", str(exc))
            resp = None
        except httpx.HTTPError as exc:
            self.emit("fetch_error", f"{url}: {exc}")
            resp = None
        self._fetched[url] = resp
        return resp

    # -- step 1 ---------------------------------------------------------------
    def candidate_roots(self, product_url: str) -> list[str]:
        if "://" not in product_url:
            product_url = f"https://{product_url}"
        domain = registrable_domain(product_url)
        roots: list[str] = []
        home = self._get(product_url)
        if home is not None and home.status_code < 400:
            for href in HREF.findall(home.text):
                absolute = urljoin(str(home.url), href)
                host = urlparse(absolute).hostname or ""
                if host.endswith(domain) and DOC_HINT.search(absolute):
                    root = f"{urlparse(absolute).scheme}://{host}/"
                    if root not in roots:
                        roots.append(root)
        for sub in DOC_SUBDOMAINS:
            root = f"https://{sub}.{domain}/"
            if root not in roots:
                roots.append(root)
        return roots

    # -- step 2/3 -------------------------------------------------------------
    def _spec_candidates_from_root(self, root: str, result: DiscoveryResult) -> list[tuple[str, str]]:
        found: list[tuple[str, str]] = []
        llms = self._get(urljoin(root, "/llms.txt"))
        if llms is not None and llms.status_code == 200 and "text/html" not in llms.headers.get("content-type", ""):
            result.llms_txt[root] = llms.text
            for url in URL_IN_TEXT.findall(llms.text):
                if SPEC_HINT.search(url):
                    found.append((url.rstrip(".,"), f"llms.txt on {root}"))
        page = self._get(root)
        if page is not None and page.status_code < 400:
            for href in HREF.findall(page.text):
                if SPEC_HINT.search(href):
                    found.append((urljoin(str(page.url), href), f"link on {root}"))
        for path in WELL_KNOWN:
            found.append((urljoin(root, path), f"well-known path on {root}"))
        return found

    def _resolve(self, url: str, via: str, index_url: str | None = None) -> list[FoundSpec]:
        resp = self._get(url)
        if resp is None or resp.status_code >= 400:
            return []
        doc = parse_spec(resp.text)
        if doc is not None:
            return [FoundSpec(url=str(resp.url), document=doc, found_via=via, index_url=index_url)]
        # an HTML "API index" that links to several specs: follow one level only
        if index_url is None and "html" in resp.headers.get("content-type", ""):
            specs: list[FoundSpec] = []
            for href in HREF.findall(resp.text):
                if re.search(r"\.(json|ya?ml)$", href, re.I):
                    specs += self._resolve(urljoin(str(resp.url), href), f"{via} -> index {url}", index_url=url)
            return specs
        return []

    def discover(self, product_url: str) -> DiscoveryResult:
        result = DiscoveryResult()
        self.emit("roots", f"Looking for developer docs for {product_url}")
        result.roots = self.candidate_roots(product_url)
        self.emit("roots", f"Candidate doc roots: {', '.join(result.roots)}", roots=result.roots)

        for root in result.roots:
            for url, via in self._spec_candidates_from_root(root, result):
                for spec in self._resolve(url, via):
                    self._add(result, spec)
            # once a root yields specs we stop probing further roots: they are
            # usually mirrors or the API host itself
            if result.specs:
                break
        if not result.specs:
            self.emit("spec", "No machine-readable spec found")
        return result

    def from_urls(self, urls: list[str]) -> DiscoveryResult:
        """The user gave the spec URL(s): skip the search. An index page is followed too."""
        result = DiscoveryResult()
        for url in urls:
            self.emit("spec", f"Reading spec URL given by the user: {url}")
            specs = self._resolve(url, "given by the user")
            if not specs:
                self.emit("spec", f"No OpenAPI or Swagger document at {url}")
            for spec in specs:
                self._add(result, spec)
        return result

    def _add(self, result: DiscoveryResult, spec: FoundSpec) -> None:
        """Keep a spec unless we already have it (same URL, or same API in another format)."""
        if any(s.url == spec.url or s.fingerprint == spec.fingerprint for s in result.specs):
            return
        result.specs.append(spec)
        self.emit(
            "spec",
            f"Found OpenAPI {spec.version} spec with {spec.operation_count} operations: {spec.url}",
            url=spec.url,
            operations=spec.operation_count,
        )
