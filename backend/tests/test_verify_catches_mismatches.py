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


def _wrong_base_url(acts):
    by_id(acts, "get_contacts").base_url = "https://api.example.com/v2"


def _wrong_content_type(acts):
    body = by_id(acts, "create_contact").request_body
    body.content_type = "application/x-www-form-urlencoded"


def _new_description(acts):
    by_id(acts, "get_contacts").description = "Something else"


def where(kind):
    return lambda report: any(m.where.startswith(kind) for m in report.mismatches)


def detail(text):
    return lambda report: any(text in m.detail for m in report.mismatches)


@pytest.mark.parametrize(
    ("mutate", "found"),
    [
        (_mutate_request_type, detail("requestBody[application/json].properties.email.type")),
        (_drop_request_property, detail("properties")),
        (_drop_required_list, detail("requestBody[application/json]")),
        (_flip_body_required, where("requestBody.required")),
        (_drop_param, where("parameters")),
        (_param_schema, detail("parameters.limit.schema")),
        (_drop_response, where("responses")),
        (_response_schema, detail("responses.200[application/json]")),
        (_break_recursion, detail("children")),
        (_rename, where("summary")),
        (_wrong_auth, where("security")),
        (_drop_action, lambda r: r.missing == ["GET /folders"]),
        (_wrong_method, lambda r: r.missing == ["DELETE /contacts/{id}"] and r.extra == ["POST /contacts/{id}"]),
        (_duplicate_endpoint, lambda r: any(d.kind == "same_endpoint" and d.is_error for d in r.duplicates)),
        (_wrong_base_url, where("servers")),
        (_wrong_content_type, where("requestBody.content_type")),
        (_new_description, where("description")),
    ],
)
def test_each_mutation_is_reported_as_what_it_is(mutate, found):
    """Not only "something failed": the report names the part that was broken."""
    acts = catalog()
    mutate(acts)
    report = run(acts)
    assert not report.ok and found(report), [(m.where, m.detail) for m in report.mismatches]


def test_true_is_not_1():
    from agentcatalog.verify.openapi_diff import Walker

    assert Walker({}).compare({"minimum": True}, {"minimum": 1}, "x") != []
    assert Walker({}).compare({"minimum": 1}, {"minimum": 1}, "x") == []
