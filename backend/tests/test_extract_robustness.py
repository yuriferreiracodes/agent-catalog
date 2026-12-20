"""Unfamiliar products publish odd specs. One bad part must not stop discovery."""

from agentcatalog.discovery.openapi_extract import base_url_of, merge_public
from agentcatalog.discovery.spec_finder import FoundSpec


def spec(document, url="https://docs.acme.test/specs/api.json"):
    return FoundSpec(url=url, document=document, found_via="test")


OK_OP = {"summary": "List things", "responses": {"200": {"description": "ok"}}}


def test_swagger_2_is_read_and_the_conversion_reported():
    events = []
    swagger = spec({"swagger": "2.0", "info": {"title": "old"}, "paths": {"/x": {"get": OK_OP}}})
    actions, _ = merge_public([swagger], emit=lambda stage, msg, **_: events.append((stage, msg)))
    assert [a.path for a in actions] == ["/x"]
    assert events and events[0][0] == "convert" and "read as OpenAPI 3.0" in events[0][1]


def test_an_unknown_version_is_skipped_and_reported():
    events = []
    odd = spec({"swagger": "1.2", "info": {"title": "older"}, "paths": {"/x": {"get": OK_OP}}})
    actions, _ = merge_public([odd], emit=lambda stage, msg, **_: events.append((stage, msg)))
    assert actions == []
    assert events and events[0][0] == "skipped" and "not supported" in events[0][1]


def test_a_bad_operation_is_skipped_and_the_rest_is_kept():
    events = []
    doc = {
        "openapi": "3.0.3",
        "info": {"title": "t", "version": "1"},
        "paths": {
            "/good": {"get": OK_OP},
            "/external": {"get": {"responses": {"200": {"$ref": "other-file.yaml#/Thing"}}}},
            "/broken": {"get": {"responses": {"200": {"$ref": "#/components/schemas/Missing"}}}},
        },
    }
    actions, _ = merge_public([spec(doc)], emit=lambda stage, msg, **_: events.append(stage))
    assert [a.path for a in actions] == ["/good"]
    assert events == ["skipped", "skipped"]


def test_relative_server_url_and_server_variables():
    relative = spec({"openapi": "3.1.0", "servers": [{"url": "/v3"}], "paths": {}})
    assert base_url_of(relative) == "https://docs.acme.test/v3"
    templated = spec(
        {
            "openapi": "3.1.0",
            "servers": [{"url": "https://{region}.api.acme.test/v1", "variables": {"region": {"default": "eu"}}}],
            "paths": {},
        }
    )
    assert base_url_of(templated) == "https://eu.api.acme.test/v1"
