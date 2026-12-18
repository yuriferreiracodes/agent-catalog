import httpx

from agentcatalog.discovery.auth_detect import detect_auth_options

from .factories import meta

PAGES = {
    "https://acme.test/": '<a href="/pricing">Pricing</a> <a href="https://other.test/login">Log in</a>'
    ' <a class="btn" href="/login"><span>Sign in</span></a>',
    "https://acme.test/login": "",
    "https://app.acme.test/sign-in": "<form>...</form>",
    "https://acme.test/llms.txt": "# Docs\n- [Quick start](https://acme.test/docs/start)\n"
    "- [Authentication](https://acme.test/docs/auth)\n",
}


def handler(request: httpx.Request) -> httpx.Response:
    url = f"{request.url.scheme}://{request.url.host}{request.url.path}"
    if url == "https://acme.test/login":
        return httpx.Response(302, headers={"location": "https://app.acme.test/sign-in"})
    if url in PAGES:
        kind = "text/plain" if url.endswith(".txt") else "text/html"
        return httpx.Response(200, text=PAGES[url], headers={"content-type": kind})
    return httpx.Response(404)


def options(catalog_meta):
    http = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)
    return detect_auth_options("acme", "https://acme.test/", catalog_meta, http)


def test_finds_api_methods_docs_and_real_login_page():
    found = options(meta().model_copy(update={"spec_sources": ["https://acme.test/spec.json"]}))
    assert [(a.id, a.kind, a.name) for a in found.api] == [
        ("api-key", "apiKey", "api-key")
    ]  # session is not an API method
    assert found.api[0].docs_url == "https://acme.test/docs/auth"
    # the product's own domain wins over other.test, and redirects are followed
    assert found.browser.login_url == "https://app.acme.test/sign-in"
    assert found.browser.steps


def test_without_catalog_only_browser_login():
    found = options(None)
    assert not found.catalog_found and found.api == []
    assert found.browser.login_url == "https://app.acme.test/sign-in"
