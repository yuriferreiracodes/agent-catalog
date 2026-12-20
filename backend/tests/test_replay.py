"""The executor, the result checks and the replay evidence, against a fake product (no network)."""

import json
import uuid

import httpx
import pytest
from pydantic import SecretStr

from agentcatalog.catalog.invocation import Credentials
from agentcatalog.catalog.model import Action, Parameter, Replay, RequestBody, Response
from agentcatalog.replay.checks import Check, run_check, suggest_check
from agentcatalog.replay.executor import Call, Executor, Result
from agentcatalog.replay.service import (
    AgentRequest,
    RunRequest,
    execute,
    linked_replays,
    replaces_summary,
    write_replays,
)
from agentcatalog.verify.evidence_scan import scan_evidence

from .factories import API_KEY, SESSION, action, contact_actions

KEY = "xkeysib-" + "k3y0" * 12
SID = "sid-" + "c00k1e" * 6
OWNER = "owner.person@acme.test"


class FakeProduct:
    """A tiny product: a contacts API (API key) and its web app's own API (session)."""

    def __init__(self):
        self.contacts: dict[str, dict] = {}
        self.sent: list[httpx.Request] = []
        self.fail_first: int | None = None  # answer this status once, then work
        self.timeouts = 0
        self.hide_created = False  # a product that "forgets" what it created

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        if self.timeouts:
            self.timeouts -= 1
            raise httpx.ReadTimeout("slow", request=request)
        if self.fail_first:
            status, self.fail_first = self.fail_first, None
            return httpx.Response(status, headers={"retry-after": "0"}, json={"message": "busy"})
        if request.url.host == "api.acme.test":
            return self.api(request)
        if request.url.host == "app.acme.test":
            return self.app(request)
        return httpx.Response(404)

    def api(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("api-key") != KEY:
            return httpx.Response(401, json={"message": "Key not found"})
        path = request.url.path.removeprefix("/v3")
        if request.method == "POST" and path == "/contacts":
            body = json.loads(request.content)
            if "@" not in body["email"]:
                return httpx.Response(400, json={"code": "invalid_parameter", "message": "email is not valid"})
            new_id = str(len(self.contacts) + 1)
            if not self.hide_created:
                self.contacts[new_id] = {"id": int(new_id), "email": body["email"].lower(), "listIds": []}
            return httpx.Response(201, json={"id": int(new_id)})
        if path.startswith("/contacts/"):
            contact_id = path.split("/")[-1]
            if contact_id not in self.contacts:
                return httpx.Response(404, json={"message": "Contact does not exist"})
            if request.method == "DELETE":
                del self.contacts[contact_id]
                return httpx.Response(204)
            if request.method == "PUT":
                self.contacts[contact_id].update(json.loads(request.content))
                return httpx.Response(204)
            return httpx.Response(200, json=self.contacts[contact_id])
        if path == "/account":
            return httpx.Response(200, json={"email": OWNER, "plan": [{"type": "free"}]})
        return httpx.Response(404)

    def app(self, request: httpx.Request) -> httpx.Response:
        if f"sid={SID}" not in request.headers.get("cookie", ""):
            return httpx.Response(302, headers={"location": "https://acme.test/login"})
        if request.url.path == "/expired":
            return httpx.Response(200, text="<html>sign in</html>", headers={"content-type": "text/html"})
        if request.url.path == "/web/contacts":
            return httpx.Response(200, json={"items": list(self.contacts.values()), "owner": {"email": OWNER}})
        if request.method == "POST" and request.url.path == "/web/actions":  # a bulk route, as some web apps have
            body = json.loads(request.content)
            if body.get("action") == "CONTACT_DELETE" and not self.hide_created:
                for contact_id in body["ids"]:
                    self.contacts.pop(str(contact_id), None)
            return httpx.Response(200, json={"message": "Process dispatched"})
        if request.url.path == "/web/permissions":
            return httpx.Response(200, json={"canExport": True, "userName": "Owner Person"})
        return httpx.Response(404)


def catalog() -> list[Action]:
    create, get, delete = contact_actions()
    update = action(
        "contacts_update",
        "PUT",
        "/contacts/{identifier}",
        parameters=[Parameter(name="identifier", location="path", required=True, schema={"type": "string"})],
        request_body=RequestBody(
            required=True,
            content={"application/json": {"type": "object", "properties": {"email": {"type": "string"}}}},
        ),
    )
    account = action(
        "account_get",
        "GET",
        "/account",
        visibility="both",
        responses={
            "200": Response(content={"application/json": {"type": "object", "required": ["email", "companyName"]}})
        },
        replay_hints={"private_endpoint": {"base_url": "https://app.acme.test", "path": "/web/contacts"}},
    )
    private = [
        action(name, "GET", path, visibility="private", base_url="https://app.acme.test", auth=["session"])
        for name, path in (
            ("web_permissions", "/web/permissions"),
            ("web_expired", "/expired"),
            ("web_missing", "/nothing"),
        )
    ]
    outside = action("elsewhere", "GET", "/x", base_url="https://api.other.test")
    return [create, get, delete, update, account, *private, outside]


def by_id(actions: list[Action]) -> dict[str, Action]:
    return {a.id: a for a in actions}


@pytest.fixture
def product():
    return FakeProduct()


def executor(product: FakeProduct, key: bool = True, session: bool = True) -> Executor:
    credentials = Credentials(
        api_keys={"api-key": SecretStr(KEY)} if key else {},
        session_cookies={"sid": SecretStr(SID)} if session else {},
        session_headers={"x-csrf-token": SecretStr("csrf-" + "t" * 20)} if session else {},
    )
    return Executor(
        "https://www.acme.test",
        [API_KEY, SESSION],
        credentials,
        lambda: httpx.Client(transport=httpx.MockTransport(product)),
        sleep=lambda seconds: None,
    )


# -- executor --------------------------------------------------------------------


def test_public_read_uses_the_api_key_and_checks_the_answer_schema(product):
    result = executor(product).run(by_id(catalog())["account_get"], route="public")
    assert result.ok and result.route == "public" and result.call.status == 200
    assert product.sent[0].headers["api-key"] == KEY and "cookie" not in product.sent[0].headers
    assert result.schema_problems == ["(root): 'companyName' is a required property"]


def test_private_action_runs_over_http_with_the_session(product):
    result = executor(product, key=False).run(by_id(catalog())["web_permissions"])
    assert result.ok and result.route == "private"
    sent = product.sent[0]
    assert f"sid={SID}" in sent.headers["cookie"] and sent.headers["x-csrf-token"].startswith("csrf-")
    assert "api-key" not in sent.headers


def test_both_action_uses_the_api_key_if_connected_else_the_web_app_endpoint(product):
    account = by_id(catalog())["account_get"]
    assert executor(product).run(account).route == "public"
    via_app = executor(product, key=False).run(account)
    assert via_app.ok and via_app.route == "private"
    assert str(product.sent[-1].url) == "https://app.acme.test/web/contacts"


def test_writes_need_confirmation_and_nothing_is_sent_before(product):
    create = by_id(catalog())["contacts_create"]
    result = executor(product).run(create, {"body": {"email": "new@example.com"}})
    assert result.outcome == "needs_confirmation" and not result.sent
    assert product.sent == []


@pytest.mark.parametrize(
    ("action_id", "inputs", "key", "session", "outcome"),
    [
        ("contacts_get", {}, True, True, "invalid_input"),  # required path value missing
        ("contacts_get", {"path": {"identifier": "1"}, "query": {"nope": 1}}, True, True, "invalid_input"),
        ("contacts_get", {"path": {"identifier": "1"}}, False, True, "no_credentials"),
        ("web_permissions", {}, True, False, "no_credentials"),
        ("elsewhere", {}, True, True, "blocked"),  # the key would leave the product's domain
    ],
)
def test_nothing_is_sent_when_the_request_is_not_right(product, action_id, inputs, key, session, outcome):
    result = executor(product, key, session).run(by_id(catalog())[action_id], inputs)
    assert result.outcome == outcome and not result.sent
    assert product.sent == []


def test_not_connected_says_what_to_connect(product):
    actions = by_id(catalog())
    both = executor(product, key=False, session=False).run(actions["account_get"])
    assert both.message == (
        "not connected: account_get needs an API key or a signed-in session (connect it in Connections)"
    )
    private = executor(product, key=True, session=False).run(actions["web_permissions"])
    assert private.message.endswith("needs a signed-in session (connect it in Connections)")
    assert product.sent == []


def test_product_errors_are_explained(product):
    actions = by_id(catalog())
    bad_key = Executor(
        "https://acme.test",
        [API_KEY],
        Credentials(api_keys={"api-key": SecretStr("wrong")}),
        lambda: httpx.Client(transport=httpx.MockTransport(product)),
    )
    assert bad_key.run(actions["account_get"], route="public").outcome == "auth_failed"
    signed_out = Executor(
        "https://acme.test",
        [SESSION],
        Credentials(session_cookies={"sid": SecretStr("old")}),
        lambda: httpx.Client(transport=httpx.MockTransport(product)),
    )
    assert signed_out.run(actions["web_permissions"]).outcome == "not_signed_in"  # 302 to login
    expired = executor(product).run(actions["web_expired"])
    assert expired.outcome == "not_signed_in" and "HTML" in expired.message
    missing = executor(product).run(actions["contacts_get"], {"path": {"identifier": "9"}})
    assert missing.outcome == "http_error" and missing.message == "HTTP 404: Contact does not exist"
    invalid = executor(product).run(actions["contacts_create"], {"body": {"email": "x"}}, confirmed=True)
    assert invalid.message == "HTTP 400: email is not valid"


def test_reads_are_retried_once_on_busy_answers_and_timeouts_writes_never(product):
    actions = by_id(catalog())
    product.fail_first = 503
    result = executor(product).run(actions["account_get"], route="public")
    assert result.ok and result.call.attempts == 2
    product.timeouts = 2
    slow = executor(product).run(actions["account_get"], route="public")
    assert slow.outcome == "timeout" and slow.call.attempts == 2
    product.sent.clear()
    product.fail_first = 503
    write = executor(product).run(actions["contacts_create"], {"body": {"email": "a@example.com"}}, confirmed=True)
    assert write.outcome == "http_error" and len(product.sent) == 1  # a write is never sent twice


# -- checks in the product ---------------------------------------------------------


def run(product, action_id, inputs, **request):
    actions = catalog()
    return execute(
        "acme",
        3,
        by_id(actions)[action_id],
        actions,
        executor(product),
        (AgentRequest if "chat" in request else RunRequest)(inputs=inputs, **request),
        sleep=lambda s: None,
    )


def test_create_is_checked_by_reading_the_new_item_back(product):
    record = run(product, "contacts_create", {"body": {"email": "Eduardo@Example.com"}}, confirm=True)
    assert record.outcome == "ok" and record.status == "passed"
    check = record.verification
    assert check.passed and check.action_id == "contacts_get" and check.expected_values == 1
    assert [s["role"] for s in record.samples] == ["action", "check"]
    assert record.samples[1]["request"]["url"] == "https://api.acme.test/v3/contacts/1"


def test_a_create_the_product_does_not_keep_fails_the_check(product):
    product.hide_created = True
    record = run(product, "contacts_create", {"body": {"email": "lost@example.com"}}, confirm=True)
    assert record.outcome == "ok" and record.status == "failed"
    assert record.verification.problems == ["HTTP 404: Contact does not exist"]
    assert record.verification.attempts == 3  # waited for a slow product before failing


def test_update_and_delete_are_checked(product):
    product.contacts["1"] = {"id": 1, "email": "old@example.com"}
    updated = run(
        product, "contacts_update", {"path": {"identifier": "1"}, "body": {"email": "new@example.com"}}, confirm=True
    )
    assert updated.status == "passed" and updated.verification.reason == "the item shows the 1 new value(s)"
    assert updated.verification.expected_values == 1
    deleted = run(product, "contacts_delete", {"path": {"identifier": "1"}}, confirm=True)
    assert deleted.status == "passed" and deleted.verification.expected_status == 404


def test_write_without_a_read_action_is_unverified_unless_a_check_is_given(product):
    actions = [a for a in catalog() if a.id != "contacts_get"]
    create = by_id(actions)["contacts_create"]
    request = RunRequest(inputs={"body": {"email": "a@example.com"}}, confirm=True)
    record = execute("acme", 1, create, actions, executor(product), request)
    assert record.status == "unverified" and record.verification is None
    # the agent gives its own check: here, the web app's contact list shows the new email
    check = Check(action_id="account_get", route="private", contains=["B@example.com"], reason="in the list")
    request = RunRequest(inputs={"body": {"email": "b@example.com"}}, confirm=True, check=check)
    assert execute("acme", 1, create, actions, executor(product), request).status == "passed"


def bulk_action() -> Action:
    return action(
        "contacts_bulk_action",
        "POST",
        "/web/actions",
        visibility="private",
        category="contacts",
        base_url="https://app.acme.test",
        auth=["session"],
        request_body=RequestBody(required=True, content={"application/json": {"type": "object"}}),
    )


@pytest.mark.parametrize(
    ("body", "ignored", "status"),
    [
        # names a delete and the items: the item must then read 404
        ({"action": "CONTACT_DELETE", "ids": [15], "searchBy": ""}, False, "passed"),
        # the product said 200 but kept the item
        ({"action": "CONTACT_DELETE", "ids": [15]}, True, "failed"),
        # names something else: no read can tell whether it worked
        ({"action": "CONTACT_EXPORT", "ids": [15]}, False, "unverified"),
    ],
)
def test_a_bulk_delete_is_checked_by_reading_the_item(product, body, ignored, status):
    product.contacts["15"] = {"id": 15, "email": "bulk@example.com"}
    product.hide_created = ignored
    actions = [*catalog(), bulk_action()]
    request = RunRequest(inputs={"body": body}, confirm=True)
    record = execute("acme", 1, actions[-1], actions, executor(product), request, sleep=lambda s: None)
    assert record.outcome == "ok" and record.status == status
    if status != "unverified":
        assert record.verification.action_id == "contacts_get" and record.verification.expected_status == 404
        assert record.samples[1]["request"]["url"] == "https://api.acme.test/v3/contacts/15"


def test_a_check_may_only_read(product):
    actions = catalog()
    result = run_check(Check(action_id="contacts_delete"), actions, executor(product), lambda s: None)
    assert not result.passed and "may only read" in result.message


def test_suggest_check_needs_a_new_id_and_a_matching_read_action(product):
    actions = catalog()
    create = by_id(actions)["contacts_create"]
    result = executor(product).run(create, {"body": {"email": "c@example.com"}}, confirmed=True)
    assert suggest_check(create, {}, result, actions).inputs == {"path": {"identifier": "1"}}
    result.call.body = {"created": True}  # no id in the answer
    assert suggest_check(create, {}, result, actions) is None


def test_failed_and_not_sent_runs_are_marked(product):
    assert run(product, "contacts_create", {"body": {"email": "a@example.com"}}).status == "not_run"
    assert run(product, "contacts_get", {"path": {"identifier": "404"}}).status == "failed"
    assert run(product, "web_permissions", {}).status == "passed"


# -- evidence --------------------------------------------------------------------------


CHAT = uuid.uuid4().hex


def test_replay_evidence_has_no_credentials_or_personal_data(product, tmp_path):
    records = [
        run(product, "contacts_create", {"body": {"email": "eduardo@example.com"}}, confirm=True, chat=CHAT),
        run(product, "account_get", {}, route="public"),
        run(product, "account_get", {}, route="private"),
        run(product, "web_permissions", {}),
    ]
    text = "".join(r.model_dump_json() for r in records)
    for secret in (KEY, SID, "csrf-" + "t" * 20, OWNER, "Owner Person", "eduardo@example.com"):
        assert secret not in text
    assert records[0].by_fresh_agent and len(records[0].chat) == 12  # a full chat id would look like a token
    assert records[0].inputs == {"body": {"email": "***"}}
    headers = records[0].samples[0]["request"]["headers"]
    assert headers["api-key"] == "***" and "cookie" not in {h.lower() for h in headers}
    assert write_replays(tmp_path / "replays", records, keep={r.id for r in records}) == 4
    assert scan_evidence(tmp_path) == []


def test_export_keeps_only_linked_replays(product, tmp_path):
    """Old runs leave the folder; a file something links to stays, even if MongoDB no longer has it."""
    a, b, c = (run(product, "account_get", {}, route="public") for _ in range(3))
    evidence = tmp_path / "evidence"
    (evidence / "e2e").mkdir(parents=True)
    (evidence / "e2e" / "report.md").write_text(f"- replays/{b.id}.json\n- replays/linked-but-gone.json")
    replays = evidence / "replays"
    write_replays(replays, [a, b, c], keep={a.id, b.id, c.id})
    (replays / "linked-but-gone.json").write_text("{}")
    action = by_id(catalog())["account_get"]
    action.replay.evidence = a.evidence_path

    assert write_replays(replays, [a, b, c], keep=linked_replays(evidence, [action])) == 2
    assert sorted(p.stem for p in replays.glob("*.json")) == sorted([a.id, b.id, "linked-but-gone"])


class Lists(FakeProduct):
    """Lists with integer ids, like many products: `GET /contacts/lists/{listId}` wants an integer."""

    def api(self, request):
        if request.headers.get("api-key") == KEY and request.method == "POST" and request.url.path == "/v3/lists":
            return httpx.Response(201, json={"id": 3})
        if request.headers.get("api-key") == KEY and request.url.path == "/v3/lists/3":
            return httpx.Response(200, json={"id": 3, "name": "Newsletter", "folderId": 1})
        return super().api(request)


def test_a_new_integer_id_is_read_back_as_an_integer():
    """A real run failed its own check: the new list id was sent as '3' to an integer path parameter."""
    body = RequestBody(content={"application/json": {"type": "object", "properties": {"name": {"type": "string"}}}})
    create = action("lists_create", "POST", "/lists", request_body=body)
    list_id = Parameter(name="listId", location="path", required=True, schema={"type": "integer"})
    get = action("lists_get", "GET", "/lists/{listId}", parameters=[list_id])
    actions = [create, get]
    request = RunRequest(inputs={"body": {"name": "Newsletter"}}, confirm=True)
    record = execute("acme", 1, create, actions, executor(Lists()), request, sleep=lambda s: None)
    assert record.verification.problems == []
    assert record.status == "passed" and record.verification.action_id == "lists_get"
    assert record.samples[1]["request"]["url"] == "https://api.acme.test/v3/lists/3"


class Members(FakeProduct):
    """List 4 and its members: add and remove really change who is in it."""

    def __init__(self, keep=True):
        super().__init__()
        self.members: list[str] = []
        self.keep = keep  # False: answers 201 but does not add (the check must catch it)

    def api(self, request):
        path = request.url.path
        if request.headers.get("api-key") == KEY and path.startswith("/v3/lists/4/contacts"):
            if path.endswith("/add"):
                emails = json.loads(request.content)["emails"]
                self.members += emails if self.keep else []
                return httpx.Response(201, json={"contacts": {"success": emails, "failure": []}})
            if path.endswith("/remove"):
                emails = json.loads(request.content)["emails"]
                self.members = [m for m in self.members if m not in emails]
                return httpx.Response(201, json={"contacts": {"success": emails, "failure": []}})
            return httpx.Response(200, json={"contacts": [{"id": 5, "email": m} for m in self.members], "count": 0})
        return super().api(request)


def membership_actions():
    list_id = Parameter(name="listId", location="path", required=True, schema={"type": "integer"})
    emails = RequestBody(
        content={
            "application/json": {
                "type": "object",
                "properties": {"emails": {"type": "array", "items": {"type": "string"}}},
            }
        }
    )
    add = action("lists_add", "POST", "/lists/{listId}/contacts/add", parameters=[list_id], request_body=emails)
    remove = action(
        "lists_remove", "POST", "/lists/{listId}/contacts/remove", parameters=[list_id], request_body=emails
    )
    members = action("lists_members", "GET", "/lists/{listId}/contacts", parameters=[list_id])
    return [add, remove, members]


def run_membership(product, action_id, email="eduardo@example.com"):
    actions = membership_actions()
    request = RunRequest(inputs={"path": {"listId": 4}, "body": {"emails": [email]}}, confirm=True)
    return execute("acme", 1, by_id(actions)[action_id], actions, executor(product), request, sleep=lambda s: None)


def test_add_to_a_list_is_checked_by_reading_the_list():
    """A real run: "add Eduardo to Newsletter" was unverified (no GET with the same path shape)."""
    record = run_membership(Members(), "lists_add")
    assert record.status == "passed" and record.verification.action_id == "lists_members"
    assert record.verification.expected_values == 1
    assert record.samples[1]["request"]["url"] == "https://api.acme.test/v3/lists/4/contacts"
    assert "eduardo" not in record.verification.reason  # the reason goes to the evidence


def test_an_add_the_product_did_not_keep_fails_the_check():
    record = run_membership(Members(keep=False), "lists_add")
    assert record.status == "failed"
    assert record.verification.problems == ["value '***' not found in the answer"]  # the email is redacted


def test_remove_from_a_list_is_checked_too():
    product = Members()
    product.members = ["eduardo@example.com"]
    record = run_membership(product, "lists_remove")
    assert record.status == "passed" and "no longer shows" in record.verification.reason


def test_a_settings_change_is_checked_with_a_read_that_has_no_path_values():
    """PATCH /settings -> GET /settings: the read-back gets no `path` block (its schema does not allow one)."""
    body = {"type": "object", "properties": {"tracking": {"type": "boolean"}}, "required": ["tracking"]}
    change = action(
        "settings_update",
        "PATCH",
        "/settings",
        request_body=RequestBody(required=True, content={"application/json": body}),
    )
    read = action("settings_get", "GET", "/settings")
    state = {"tracking": True}

    def product(request: httpx.Request) -> httpx.Response:
        if request.method == "PATCH":
            state.update(json.loads(request.content))
            return httpx.Response(204)
        return httpx.Response(200, json={"tracking": state["tracking"], "name": "Acme settings"})

    actions = [change, read]
    request = RunRequest(inputs={"body": {"tracking": False}}, confirm=True)
    record = execute("acme", 1, change, actions, executor(product), request, sleep=lambda s: None)
    assert record.status == "passed", record.verification
    assert record.verification.action_id == "settings_get" and record.verification.problems == []


def settings_product(keeps_changes: bool):
    """A settings page with a flag: PATCH /settings, read with GET /settings."""
    body = {"type": "object", "properties": {"tracking": {"type": "boolean"}}, "required": ["tracking"]}
    change = action(
        "settings_update",
        "PATCH",
        "/settings",
        request_body=RequestBody(required=True, content={"application/json": body}),
    )
    read = action("settings_get", "GET", "/settings")
    state = {"tracking": True}

    def product(request: httpx.Request) -> httpx.Response:
        if request.method == "PATCH":
            if keeps_changes:
                state.update(json.loads(request.content))
            return httpx.Response(204)
        # other flags and numbers are in the answer too: a bare `false` or `0` must not be enough
        return httpx.Response(200, json={"settings": {"tracking": state["tracking"]}, "other": False, "count": 0})

    return [change, read], product


@pytest.mark.parametrize("keeps_changes, status", [(True, "passed"), (False, "failed")])
def test_a_flag_change_is_compared_under_its_own_key(keeps_changes, status):
    """A boolean was skipped before, so a PATCH the product ignored still "passed" (0 values compared)."""
    actions, product = settings_product(keeps_changes)
    request = RunRequest(inputs={"body": {"tracking": False}}, confirm=True)
    record = execute("acme", 1, actions[0], actions, executor(product), request, sleep=lambda s: None)
    assert record.status == status, record.verification
    assert record.verification.expected_values == 1
    if status == "failed":
        assert record.verification.problems == ["field 'tracking' does not have the sent value (bool)"]


def test_false_is_not_zero_and_a_missing_field_fails():
    check = Check(action_id="settings_get", fields={"count": False})
    actions, product = settings_product(True)
    verification = run_check(check, actions, executor(product), sleep=lambda s: None, attempts=1)
    assert not verification.passed
    missing = Check(action_id="settings_get", fields={"colour": "blue"})
    verification = run_check(missing, actions, executor(product), sleep=lambda s: None, attempts=1)
    assert verification.problems == ["field 'colour' not found in the answer"]


def test_with_no_read_of_one_item_a_list_shows_the_new_item_and_then_not():
    """`POST /view` and `DELETE /view/{id}/order/{o}/remove` have no `GET /view/{id}`: the list of
    shown views is the read-back. The list of what is shown comes before the hidden one."""
    web = {"base_url": "https://views.acme.test", "visibility": "private"}
    create = action("create_view", "POST", "/view", **web)
    remove = action("remove_view_from_tabs", "DELETE", "/view/{viewId}/order/{orderId}/remove", **web)
    actions = [
        create,
        remove,
        action("list_hidden_views", "GET", "/view/listing/hidden", **web),
        action(
            "list_visible_views",
            "GET",
            "/view/listing/visible",
            parameters=[Parameter(name="objectType", location="query", required=True, schema={"examples": ["deal"]})],
            **web,
        ),
        action("other_host_views", "GET", "/view/listing/visible", base_url="https://other.acme.test"),
    ]

    def answer(status, body):
        return Result("x", "private", "ok", "", call=Call(request=None, status=status, body=body))

    created = answer(201, {"data": {"id": 7, "order_id": 9}})
    check = suggest_check(create, {"body": {"name": "v", "object_type": "contact"}}, created, actions)
    assert (check.action_id, check.contains) == ("list_visible_views", [7])
    assert check.inputs == {"query": {"objectType": "contact"}}  # the sent value, not the example
    removed = answer(204, None)
    check = suggest_check(remove, {"path": {"viewId": 7, "orderId": 9}}, removed, actions)
    assert (check.action_id, check.absent) == ("list_visible_views", [7])
    assert check.inputs == {"query": {"objectType": "deal"}}  # nothing sent: the capture's example


def test_a_passing_run_by_hand_keeps_the_fresh_agent_pass_and_a_failure_replaces_it():
    fresh = Replay(status="passed", by_fresh_agent=True)
    assert not replaces_summary(fresh, "passed", by_fresh_agent=False)
    assert replaces_summary(fresh, "failed", by_fresh_agent=False)
    assert replaces_summary(fresh, "passed", by_fresh_agent=True)
    assert replaces_summary(Replay(status="passed"), "passed", by_fresh_agent=False)
