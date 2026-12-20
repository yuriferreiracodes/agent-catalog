"""Swagger / OpenAPI 2.0: the extractor reads it as 3.0, and the verifier checks it with its own reading."""

import copy

import pytest

from agentcatalog.catalog.model import Action
from agentcatalog.discovery.openapi_extract import merge_public
from agentcatalog.discovery.spec_finder import FoundSpec
from agentcatalog.verify.openapi_diff import verify

URL = "https://api.acme.test/swagger.json"
SPEC = {
    "swagger": "2.0",
    "info": {"title": "Acme", "version": "1"},
    "host": "api.acme.test",
    "basePath": "/v2",
    "schemes": ["https"],
    "consumes": ["application/json"],
    "produces": ["application/json"],
    "securityDefinitions": {"api_key": {"type": "apiKey", "in": "header", "name": "X-Api-Key"}},
    "security": [{"api_key": []}],
    "parameters": {"Limit": {"name": "limit", "in": "query", "type": "integer", "maximum": 100}},
    "definitions": {
        "Subscriber": {
            "type": "object",
            "required": ["email"],
            "properties": {"email": {"type": "string"}, "groups": {"type": "array", "items": {"type": "integer"}}},
        },
        "Group": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "children": {"type": "array", "items": {"$ref": "#/definitions/Group"}},
            },
        },
    },
    "paths": {
        "/subscribers": {
            "get": {
                "operationId": "listSubscribers",
                "summary": "List subscribers",
                "tags": ["subscribers"],
                "parameters": [
                    {"$ref": "#/parameters/Limit"},
                    {
                        "name": "tags",
                        "in": "query",
                        "type": "array",
                        "items": {"type": "string"},
                        "collectionFormat": "csv",
                    },
                ],
                "responses": {
                    "200": {
                        "description": "ok",
                        "schema": {"type": "array", "items": {"$ref": "#/definitions/Subscriber"}},
                    }
                },
            },
            "post": {
                "operationId": "createSubscriber",
                "summary": "Create a subscriber",
                "tags": ["subscribers"],
                "parameters": [
                    {"name": "body", "in": "body", "required": True, "schema": {"$ref": "#/definitions/Subscriber"}}
                ],
                "responses": {"201": {"description": "created"}, "400": {"description": "bad"}},
            },
        },
        "/groups/{id}": {
            "parameters": [{"name": "id", "in": "path", "required": True, "type": "integer"}],
            "get": {
                "operationId": "getGroup",
                "tags": ["groups"],
                "responses": {"200": {"description": "ok", "schema": {"$ref": "#/definitions/Group"}}},
            },
        },
        "/import": {
            "post": {
                "operationId": "importFile",
                "tags": ["subscribers"],
                "consumes": ["multipart/form-data"],
                "parameters": [
                    {"name": "file", "in": "formData", "type": "file", "required": True},
                    {"name": "note", "in": "formData", "type": "string", "description": "a note"},
                ],
                "responses": {"202": {"description": "accepted"}},
            }
        },
    },
}


def catalog(spec=SPEC) -> list[Action]:
    actions, _ = merge_public([FoundSpec(url=URL, document=copy.deepcopy(spec), found_via="test")])
    return [Action.model_validate_json(a.model_dump_json(by_alias=True)) for a in actions]


def by_id(actions, action_id):
    return next(a for a in actions if a.id == action_id)


def test_a_swagger_2_spec_becomes_actions_in_openapi_3_shape():
    acts = catalog()
    assert len(acts) == 4
    listing = by_id(acts, "list_subscribers")
    assert listing.base_url == "https://api.acme.test/v2" and listing.auth == ["api_key"]
    assert {p.name: p.schema_ for p in listing.parameters} == {
        "limit": {"type": "integer", "maximum": 100},
        "tags": {"type": "array", "items": {"type": "string"}},
    }
    assert listing.responses["200"].content["application/json"]["items"]["required"] == ["email"]
    create = by_id(acts, "create_subscriber")
    assert create.request_body.required and create.request_body.content_type == "application/json"
    upload = by_id(acts, "import_file")
    assert upload.request_body.content_type == "multipart/form-data"
    assert upload.request_body.content["multipart/form-data"]["properties"]["file"] == {
        "type": "string",
        "format": "binary",
    }
    group = by_id(acts, "get_group").responses["200"].content["application/json"]
    assert group["properties"]["children"]["items"] == {"$recursive": "#/components/schemas/Group"}


def test_the_verifier_reads_the_original_2_0_spec_and_agrees():
    report = verify(catalog(), [(URL, SPEC)])
    assert report.ok, [(m.where, m.detail) for m in report.mismatches]
    assert report.official_ops == report.matched_ops == 4


def _body_type(acts):
    by_id(acts, "create_subscriber").request_body.content["application/json"]["properties"]["email"]["type"] = "integer"


def _param_max(acts):
    next(p for p in by_id(acts, "list_subscribers").parameters if p.name == "limit").schema_["maximum"] = 50


def _form_required(acts):
    del by_id(acts, "import_file").request_body.content["multipart/form-data"]["required"]


def _server(acts):
    by_id(acts, "get_group").base_url = "https://api.acme.test/v3"


def _recursion(acts):
    group = by_id(acts, "get_group").responses["200"].content["application/json"]
    group["properties"]["children"]["items"] = {"type": "object"}


@pytest.mark.parametrize("mutate", [_body_type, _param_max, _form_required, _server, _recursion])
def test_a_wrong_2_0_catalog_is_caught(mutate):
    acts = catalog()
    mutate(acts)
    assert not verify(acts, [(URL, SPEC)]).ok
