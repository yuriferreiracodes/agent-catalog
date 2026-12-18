"""The verifier is only useful if it fails when the catalog is wrong.

We extract a small spec, round-trip it through JSON (as the agent reads it from
disk), check it passes, then break it in specific ways and check each break is
reported.
"""

import copy

import pytest

from agentcatalog.catalog.model import Action
from agentcatalog.discovery.openapi_extract import merge_public
from agentcatalog.discovery.spec_finder import FoundSpec
from agentcatalog.verify.openapi_diff import verify

SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "Test", "version": "1"},
    "servers": [{"url": "https://api.example.com/v3"}],
    "components": {
        "securitySchemes": {"api-key": {"type": "apiKey", "in": "header", "name": "api-key"}},
        "parameters": {"Limit": {"name": "limit", "in": "query", "schema": {"type": "integer", "maximum": 50}}},
        "schemas": {
            "Contact": {
                "type": "object",
                "required": ["email"],
                "properties": {
                    "email": {"type": "string", "format": "email"},
                    "listIds": {"type": "array", "items": {"type": "integer"}},
                },
            },
            "Folder": {  # recursive
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "children": {"type": "array", "items": {"$ref": "#/components/schemas/Folder"}},
                },
            },
        },
    },
    "security": [{"api-key": []}],
    "paths": {
        "/contacts": {
            "get": {
                "operationId": "getContacts",
                "summary": "List contacts",
                "tags": ["contacts"],
                "parameters": [{"$ref": "#/components/parameters/Limit"}],
                "responses": {
                    "200": {
                        "description": "ok",
                        "content": {
                            "application/json": {
                                "schema": {"type": "array", "items": {"$ref": "#/components/schemas/Contact"}}
                            }
                        },
                    }
                },
            },
            "post": {
                "operationId": "createContact",
                "summary": "Create a contact",
                "tags": ["contacts"],
                "requestBody": {
                    "required": True,
                    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Contact"}}},
                },
                "responses": {"201": {"description": "created"}, "400": {"description": "bad request"}},
            },
        },
        "/contacts/{id}": {
            "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "delete": {
                "operationId": "deleteContact",
                "summary": "Delete a contact",
                "tags": ["contacts"],
                "responses": {"204": {"description": "deleted"}},
            },
        },
        "/folders": {
            "get": {
                "operationId": "getFolders",
                "summary": "List folders",
                "tags": ["folders"],
                "responses": {
                    "200": {
                        "description": "ok",
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Folder"}}},
                    }
                },
            }
        },
    },
}


def catalog() -> list[Action]:
    actions, _ = merge_public([FoundSpec(url="https://x/spec.json", document=copy.deepcopy(SPEC), found_via="test")])
    # simulate what the agent reads: JSON on disk
    return [Action.model_validate_json(a.model_dump_json(by_alias=True)) for a in actions]


def by_id(actions, action_id):
    return next(a for a in actions if a.id == action_id)


def run(actions):
    return verify(actions, [("https://x/spec.json", SPEC)])


def test_clean_catalog_passes():
    report = run(catalog())
    assert report.ok, report.mismatches
    assert report.official_ops == report.matched_ops == 4


def test_path_level_params_are_merged():
    action = by_id(catalog(), "delete_contact")
    assert [(p.name, p.location, p.required) for p in action.parameters] == [("id", "path", True)]


def test_recursive_schema_is_marked():
    action = by_id(catalog(), "get_folders")
    items = action.responses["200"].content["application/json"]["properties"]["children"]["items"]
    assert items == {"$recursive": "#/components/schemas/Folder"}


def _mutate_request_type(acts):
    by_id(acts, "create_contact").request_body.content["application/json"]["properties"]["email"]["type"] = "integer"


def _drop_request_property(acts):
    del by_id(acts, "create_contact").request_body.content["application/json"]["properties"]["listIds"]


def _drop_required_list(acts):
    del by_id(acts, "create_contact").request_body.content["application/json"]["required"]


def _flip_body_required(acts):
    by_id(acts, "create_contact").request_body.required = False


def _drop_param(acts):
    by_id(acts, "get_contacts").parameters.clear()


def _param_schema(acts):
    by_id(acts, "get_contacts").parameters[0].schema_["maximum"] = 100


def _drop_response(acts):
    del by_id(acts, "create_contact").responses["400"]


def _response_schema(acts):
    by_id(acts, "get_contacts").responses["200"].content["application/json"]["items"]["properties"]["email"][
        "format"
    ] = "uri"


def _break_recursion(acts):
    resp = by_id(acts, "get_folders").responses["200"].content["application/json"]
    resp["properties"]["children"]["items"] = {"type": "object"}


def _rename(acts):
    by_id(acts, "delete_contact").name = "Remove contact"


def _wrong_auth(acts):
    by_id(acts, "delete_contact").auth = []


def _drop_action(acts):
    acts.remove(by_id(acts, "get_folders"))


def _wrong_method(acts):
    by_id(acts, "delete_contact").method = "POST"


def _duplicate_endpoint(acts):
    copy_ = by_id(acts, "get_contacts").model_copy(
        deep=True, update={"id": "web_list_contacts", "visibility": "private"}
    )
    acts.append(copy_)


@pytest.mark.parametrize(
    "mutate",
    [
        _mutate_request_type,
        _drop_request_property,
        _drop_required_list,
        _flip_body_required,
        _drop_param,
        _param_schema,
        _drop_response,
        _response_schema,
        _break_recursion,
        _rename,
        _wrong_auth,
        _drop_action,
        _wrong_method,
        _duplicate_endpoint,
    ],
)
def test_each_mutation_is_reported(mutate):
    acts = catalog()
    mutate(acts)
    assert not run(acts).ok
