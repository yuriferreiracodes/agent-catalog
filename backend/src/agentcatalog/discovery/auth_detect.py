"""Which ways can a user connect an account to this product?

Generic, no product-specific code:

* API methods: the spec's `securitySchemes` (already in the catalog metadata), plus a
  link to the docs page about authentication when the docs site lists one in
  `llms.txt`.
* Browser login: every web app has one. We look for a "Log in" / "Sign in" link on the
  product's homepage and follow redirects to the real login page.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import httpx
from pydantic import BaseModel, Field

from agentcatalog.catalog.model import CatalogMeta
from agentcatalog.discovery.spec_finder import USER_AGENT, registrable_domain
from agentcatalog.discovery.url_guard import BlockedURL, guarded_client

LOGIN_HINT = re.compile(r"\b(log\s?-?in|sign\s?-?in)\b", re.I)
ANCHOR = re.compile(r"""<a\b[^>]*?href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", re.I | re.S)
TAG = re.compile(r"<[^>]+>")
MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")

SESSION_STEPS = [
    "Open the login page and sign in with your own account.",
    "Open the browser DevTools (F12) and go to the Network tab. Filter by Fetch/XHR.",
    "Click around in the app, then pick a GET request sent to the app's own domain.",
    "Right click it > Copy > Copy as cURL (bash) in Chrome or Edge, Copy as cURL (POSIX) in Firefox. Paste it here.",
    "The app keeps only the cookies and auth headers, encrypted, and tests them with that same GET request.",
]


class ApiAuthOption(BaseModel):
    id: str
    kind: str
    location: str = ""
    name: str = ""
    description: str = ""
    docs_url: str | None = None


class BrowserLoginOption(BaseModel):
    login_url: str | None = None
    steps: list[str] = Field(default_factory=lambda: list(SESSION_STEPS))


class AuthOptions(BaseModel):
    product: str
    product_url: str
    catalog_found: bool
    api: list[ApiAuthOption] = Field(default_factory=list)
    browser: BrowserLoginOption = Field(default_factory=BrowserLoginOption)


def find_login_url(product_url: str, client: httpx.Client) -> str | None:
    """First "log in"/"sign in" link on the homepage, preferring the product's own domain."""
    try:
        home = client.get(product_url)
    except (httpx.HTTPError, BlockedURL):
        return None
    domain = registrable_domain(product_url)
    candidates: list[str] = []
    for href, text in ANCHOR.findall(home.text):
        label = TAG.sub(" ", text)
        if LOGIN_HINT.search(label) or LOGIN_HINT.search(href.replace("-", " ").replace("/", " ")):
            url = urljoin(str(home.url), href)
            if urlparse(url).scheme in ("http", "https"):
                candidates.append(url)
    candidates.sort(key=lambda u: not (urlparse(u).hostname or "").endswith(domain))
    for url in candidates[:3]:
        try:
            resp = client.get(url)
        except (httpx.HTTPError, BlockedURL):
            continue
        if resp.status_code < 400:
            return str(resp.url)  # after redirects: the real login page
    return None


def find_auth_docs(meta: CatalogMeta, client: httpx.Client) -> str | None:
    """A docs page about authentication, from the docs site's llms.txt."""
    for source in meta.spec_sources:
        parsed = urlparse(source)
        try:
            resp = client.get(f"{parsed.scheme}://{parsed.hostname}/llms.txt")
        except (httpx.HTTPError, BlockedURL):
            continue
        if resp.status_code != 200 or "html" in resp.headers.get("content-type", ""):
            continue
        for label, url in MD_LINK.findall(resp.text):
            if re.search(r"auth", label, re.I):
                return url.removesuffix("/llms.txt")
    return None


def detect_auth_options(
    product: str, product_url: str, meta: CatalogMeta | None, client: httpx.Client | None = None
) -> AuthOptions:
    with client or guarded_client(USER_AGENT, timeout=20) as http:
        docs = find_auth_docs(meta, http) if meta else None
        api = [
            ApiAuthOption(
                id=m.id, kind=m.kind, location=m.location, name=m.name, description=m.description, docs_url=docs
            )
            for m in (meta.auth_methods if meta else [])
            if m.kind != "session"
        ]
        return AuthOptions(
            product=product,
            product_url=product_url,
            catalog_found=meta is not None,
            api=api,
            browser=BrowserLoginOption(login_url=find_login_url(product_url, http)),
        )
