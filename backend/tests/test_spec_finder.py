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
