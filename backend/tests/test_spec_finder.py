"""Discovery on a fake product, no network: homepage -> docs site -> llms.txt ->
HTML index of specs -> specs. The same spec is served as JSON and YAML."""

import json

import httpx
import yaml

from agentcatalog.discovery.spec_finder import SpecFinder


def spec(title: str, path: str) -> dict:
    return {
        "openapi": "3.1.0",
        "info": {"title": title, "version": "1"},
        "paths": {path: {"get": {"responses": {"200": {"description": "ok"}}}}},
    }


CONTACTS, BILLING = spec("Contacts", "/contacts"), spec("Billing", "/invoices")
HTML = {"content-type": "text/html"}

ROUTES = {
    "https://acme.test/": (HTML, '<a href="https://developers.acme.test/docs">API</a>'),
    "https://developers.acme.test/llms.txt": (
        {"content-type": "text/plain"},
        "## OpenAPI\n- [All specs](https://developers.acme.test/openapi.json)\n",
    ),
    "https://developers.acme.test/openapi.json": (
        HTML,
        '<a href="specs/contacts.json">c</a><a href="specs/contacts.yaml">c</a><a href="specs/billing.json">b</a>',
    ),
    "https://developers.acme.test/specs/contacts.json": ({}, json.dumps(CONTACTS)),
    "https://developers.acme.test/specs/contacts.yaml": ({}, yaml.safe_dump(CONTACTS)),
    "https://developers.acme.test/specs/billing.json": ({}, json.dumps(BILLING)),
}


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if url not in ROUTES:
        return httpx.Response(404)
    headers, body = ROUTES[url]
    return httpx.Response(200, headers=headers, text=body)


def test_finds_specs_through_llms_txt_and_an_index_page():
    events = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with SpecFinder(client=client, emit=lambda stage, msg, **_: events.append(stage)) as finder:
        result = finder.discover("acme.test")

    assert result.roots[0] == "https://developers.acme.test/"
    titles = sorted(s.document["info"]["title"] for s in result.specs)
    assert titles == ["Billing", "Contacts"]  # the YAML copy of Contacts is dropped
    assert {s.index_url for s in result.specs} == {"https://developers.acme.test/openapi.json"}
    assert "spec" in events


def test_reports_nothing_when_there_is_no_spec():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    with SpecFinder(client=client) as finder:
        assert finder.discover("https://nothing.test").specs == []


def test_does_not_close_a_client_it_does_not_own():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    with SpecFinder(client=client):
        pass
    assert not client.is_closed


def test_spec_urls_given_by_the_user_skip_the_search():
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with SpecFinder(client=client) as finder:
        result = finder.from_urls(["https://developers.acme.test/openapi.json"])  # an index page
    assert sorted(s.document["info"]["title"] for s in result.specs) == ["Billing", "Contacts"]
    assert result.roots == []  # no homepage, no subdomain guessing


def test_yaml_dates_stay_strings():
    from agentcatalog.discovery.spec_finder import parse_spec

    doc = parse_spec("openapi: 3.0.3\npaths: {}\nx-example:\n  created: 2023-10-06\n  at: 2023-10-06T10:00:00Z\n")
    assert doc["x-example"] == {"created": "2023-10-06", "at": "2023-10-06T10:00:00Z"}


def test_a_blocked_host_is_reported_once():
    from agentcatalog.discovery.url_guard import BlockedURL

    def handler(request):
        raise AssertionError("must not be called")

    def block(request):
        raise BlockedURL(f"{request.url.host} points to a non-public address")

    client = httpx.Client(transport=httpx.MockTransport(handler), event_hooks={"request": [block]})
    events = []
    with SpecFinder(client=client, emit=lambda stage, msg, **_: events.append(stage)) as finder:
        finder.discover("http://localhost:8000")
    assert events.count("blocked") == 6  # localhost + 5 guessed doc subdomains, once each


def test_an_index_and_a_second_spec_given_by_the_user_are_both_kept_in_order():
    """A product that publishes two specs: the catalog reads both, and verify fetches both again."""
    from agentcatalog.discovery.public import discover_public

    older = spec("Older", "/sms")
    routes = {**ROUTES, "https://api.acme.test/older.yml": ({}, yaml.safe_dump(older))}

    def two_specs(request: httpx.Request) -> httpx.Response:
        found = routes.get(str(request.url))
        return httpx.Response(200, headers=found[0], text=found[1]) if found else httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(two_specs))
    urls = ["https://developers.acme.test/openapi.json", "https://api.acme.test/older.yml"]
    meta, actions = discover_public("acme.test", spec_urls=urls, client=client)
    assert meta.spec_sources == urls
    assert sorted(a.path for a in actions) == ["/contacts", "/invoices", "/sms"]
