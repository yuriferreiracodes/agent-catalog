import pytest
from pydantic import SecretStr

from agentcatalog.catalog.invocation import Credentials, InvocationError, build_request, input_schema, success_schema
from agentcatalog.catalog.model import RequestBody

from .factories import API_KEY, SESSION, action, contact_actions

CREATE, GET, DELETE = contact_actions()
KEY = Credentials(api_keys={"api-key": SecretStr("secret-key-123")})


def test_input_schema_groups_inputs_by_location():
    schema = input_schema(GET)
    assert schema["required"] == ["path"]
    assert schema["properties"]["path"]["required"] == ["identifier"]
    assert "fields" in schema["properties"]["query"]["properties"]
    assert input_schema(CREATE)["required"] == ["body"]


def test_build_request_fills_path_query_and_auth():
    req = build_request(
        GET, {"path": {"identifier": "eduardo@example.com"}, "query": {"fields": ["a", "b"]}}, [API_KEY], KEY
    )
    assert req.url == "https://api.acme.test/v3/contacts/eduardo%40example.com"
    assert req.params == {"fields": ["a", "b"]}
    assert req.headers["api-key"] == "secret-key-123"


def test_path_values_cannot_escape_the_path():
    req = build_request(GET, {"path": {"identifier": "../admin"}}, [API_KEY], KEY)
    assert req.url.endswith("/contacts/..%2Fadmin")


def test_json_body():
    req = build_request(CREATE, {"body": {"email": "e@example.com", "listIds": [2]}}, [API_KEY], KEY)
    assert req.json == {"email": "e@example.com", "listIds": [2]}
    assert req.headers["Content-Type"] == "application/json"


@pytest.mark.parametrize(
    "inputs, expected",
    [
        ({}, "'body' is a required property"),
        ({"body": {"listIds": [2]}}, "'email' is a required property"),
        ({"body": {"email": "e@example.com", "listIds": ["x"]}}, "is not of type 'integer'"),
        ({"body": {"email": "e@example.com"}, "query": {"x": 1}}, "Additional properties"),
    ],
)
def test_bad_inputs_are_rejected_before_sending(inputs, expected):
    with pytest.raises(InvocationError, match=expected):
        build_request(CREATE, inputs, [API_KEY], KEY)


def test_missing_credentials():
    with pytest.raises(InvocationError, match="no credentials"):
        build_request(GET, {"path": {"identifier": "x"}}, [API_KEY], Credentials())


def test_session_auth_for_private_actions():
    private = action("web_stats", "GET", "/api/stats", auth=["session"])
    creds = Credentials(session_cookies={"sid": SecretStr("abc")}, session_headers={"X-Csrf-Token": SecretStr("t")})
    req = build_request(private, {}, [SESSION], creds)
    assert req.headers["Cookie"] == "sid=abc"
    assert req.headers["X-Csrf-Token"] == "t"


def test_redacted_hides_every_secret():
    req = build_request(GET, {"path": {"identifier": "x"}}, [API_KEY], KEY)
    assert "secret-key-123" not in str(req.redacted())
    assert req.redacted()["headers"]["api-key"] == "***"


def test_unsupported_body_type_is_a_clear_error():
    upload = action(
        "files_upload",
        request_body={"content_type": "multipart/form-data", "content": {"multipart/form-data": {"type": "object"}}},
    )
    with pytest.raises(InvocationError, match="not supported"):
        build_request(upload, {"body": {}}, [API_KEY], KEY)


def test_write_and_delete_need_confirmation_read_does_not():
    assert CREATE.requires_confirmation and DELETE.requires_confirmation
    assert not GET.requires_confirmation


def test_success_schema_is_the_first_2xx_with_a_body():
    assert success_schema(CREATE) == {"type": "object"}
    assert success_schema(DELETE) is None


def test_empty_one_of_options_do_not_block_every_input():
    from agentcatalog.catalog.invocation import validate_inputs

    weak = action(
        "lists_add",
        request_body=RequestBody(
            required=True,
            content={
                "application/json": {"oneOf": [{"description": "Reference to A"}, {"description": "Reference to B"}]}
            },
        ),
    )
    validate_inputs(weak, {"body": {"emails": ["a@example.com"]}})  # would fail: matches both options
    strict = action(
        "lists_add2",
        request_body=RequestBody(
            required=True,
            content={"application/json": {"oneOf": [{"type": "string"}, {"type": "integer"}]}},
        ),
    )
    with pytest.raises(InvocationError):
        validate_inputs(strict, {"body": {"emails": []}})


def test_input_example_fills_the_required_fields():
    from agentcatalog.catalog.invocation import input_example

    create, get, _ = contact_actions()
    assert input_example(create) == {"body": {"email": ""}}
    assert input_example(get) == {"path": {"identifier": ""}}
    typed = action(
        "x",
        request_body=RequestBody(
            content={
                "application/json": {
                    "type": "object",
                    "required": ["name", "folderId", "kind", "tags"],
                    "properties": {
                        "name": {"type": "string", "example": "Newsletter"},
                        "folderId": {"type": "integer"},
                        "kind": {"enum": ["a", "b"]},
                        "tags": {"type": "array"},
                        "optional": {"type": "string"},
                    },
                }
            }
        ),
    )
    assert input_example(typed) == {"body": {"name": "Newsletter", "folderId": 0, "kind": "a", "tags": []}}
