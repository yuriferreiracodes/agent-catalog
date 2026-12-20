"""Private discovery without a browser: HAR entries -> actions, captures, public/private/both."""

import json

import httpx
import pytest

from agentcatalog.catalog.classify import classify
from agentcatalog.catalog.model import Source
from agentcatalog.connections.secrets import redactor
from agentcatalog.discovery.capture import CaptureError, Exchange, api_exchanges, load_har
from agentcatalog.discovery.describe import Description, candidates, describe_with_llm, describe_with_rules
from agentcatalog.discovery.endpoints import group, heuristic_id, template, unique_ids
from agentcatalog.discovery.private import PrivateResult, discover_private, evidence_ref
from agentcatalog.discovery.private_service import endpoint_key, keep_ids, merge_private
from agentcatalog.discovery.redact import redact_again, redact_url, redact_value
from agentcatalog.discovery.schema_infer import infer_many
from agentcatalog.llm import OpenAIClient
from agentcatalog.verify.evidence_scan import scan_evidence

from .factories import action, contact_actions
from .har import acme_app, entry


def run(entries=None, public=None, describe=describe_with_rules):
    return discover_private(
        entries if entries is not None else acme_app(),
        "acme",
        "https://acme.test",
        public if public is not None else contact_actions(),
        "2026-01-01T00:00:00+00:00",
        "har",
        describe,
    )


# -- capture ------------------------------------------------------------------------


def test_only_the_products_own_api_calls_are_kept():
    kept = api_exchanges(acme_app(), "https://www.acme.test")
    urls = [f"{x.method} {x.url}" for x in kept]
    assert "GET https://app.acme.test/api/v1/contacts?limit=10&sort=desc" in urls
    assert "GET https://reports.acme.test/backend/stats/overview" in urls  # other host, same product
    assert not [u for u in urls if "static" in u or "other.test" in u or "analytics" in u]  # assets, 3rd parties
    assert not [u for u in urls if u.startswith("OPTIONS") or u.endswith("/789")]  # preflight, 404
    assert "GET https://app.acme.test/" not in urls  # HTML page
    held = [x for x in kept if not x.sent]
    assert [(x.method, x.path) for x in held] == [("POST", "/api/v1/contacts")]  # write held back, still found


def test_capture_cookies_are_hidden_in_logs():
    api_exchanges(acme_app(), "https://acme.test")
    assert "fake-session-cookie-123456" not in redactor.redact("cookie fake-session-cookie-123456")
    assert "csrf-fake-987654" not in redactor.redact("csrf-fake-987654")


@pytest.mark.parametrize("data", [b"not json", b'{"no": "log"}', "[]"])
def test_bad_har_is_refused(data):
    with pytest.raises(CaptureError):
        load_har(data)


# -- endpoints ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/api/v1/contacts/123/lists", "/api/v1/contacts/{contactId}/lists"),
        ("/lists/5f1d2c3b4a5e6f7a8b9c0d1e", "/lists/{listId}"),
        ("/users/3fa85f64-5717-4562-b3fc-2c963f66afa6", "/users/{userId}"),
        ("/contacts/jane@example.com", "/contacts/{contactId}"),
        ("/a/1/b/2", "/a/{aId}/b/{bId}"),
        ("/v3/lists_and_segments", "/v3/lists_and_segments"),  # words stay words
        ("/categories/12", "/categories/{categoryId}"),
    ],
)
def test_path_template(path, expected):
    assert template(path)[0] == expected


def test_calls_are_grouped_by_template_and_named_by_rules():
    endpoints = group(api_exchanges(acme_app(), "https://acme.test"))
    keys = [e.key for e in endpoints]
    assert "GET https://app.acme.test/api/v1/contacts/{contactId}/lists" in keys
    by_key = {e.key: e for e in endpoints}
    lists = by_key["GET https://app.acme.test/api/v1/contacts/{contactId}/lists"]
    assert len(lists.samples) == 2 and lists.path_values == {"contactId": ["123", "456"]}
    assert heuristic_id(lists) == "list_contacts_lists"
    contacts = by_key["GET https://app.acme.test/api/v1/contacts"]
    assert contacts.query_required() == {"limit"}  # sort was seen only once
    assert heuristic_id(contacts) == "get_contacts"


def test_same_id_on_two_hosts_gets_the_host_label():
    endpoints = group(
        api_exchanges(
            [
                entry("GET", "https://a.acme.test/settings", response={}),
                entry("GET", "https://b.acme.test/settings", response={}),
            ],
            "https://acme.test",
        )
    )
    assert unique_ids(["get_settings", "get_settings"], endpoints) == ["get_settings_a", "get_settings_b"]


def test_schema_inference_keeps_shape_not_values():
    schema = infer_many([{"id": 1, "email": "a@b.co", "tags": ["x"]}, {"id": 2.5, "note": None}])
    assert schema["required"] == ["id"]
    assert schema["properties"]["id"]["type"] == "number"
    assert schema["properties"]["email"] == {"type": "string", "format": "email"}
    assert schema["properties"]["tags"] == {"type": "array", "items": {"type": "string"}}
    assert "a@b.co" not in json.dumps(schema)


# -- actions + classify -------------------------------------------------------------


def test_har_becomes_private_and_both_actions():
    result = run()
    ids = {a.id for a in result.actions}
    assert ids == {"get_contacts", "list_contacts_lists", "create_contact", "get_stats_overview"}
    assert result.noise == ["GET https://app.acme.test/api/v1/feature-toggles"]

    lists = next(a for a in result.actions if a.id == "list_contacts_lists")
    assert lists.visibility == "private" and lists.auth == ["session"] and lists.effect == "read"
    assert [(p.name, p.location, p.required) for p in lists.parameters] == [("contactId", "path", True)]
    assert lists.sources[0].ref == "evidence/acme/captures/list_contacts_lists.json"
    assert lists.replay_hints["headers_seen"] == ["x-csrf-token"]  # names only

    contacts = next(a for a in result.actions if a.id == "get_contacts")
    sort = next(p for p in contacts.parameters if p.name == "sort")
    assert sort.schema_ == {"type": "string", "examples": ["desc"]}
    assert next(p for p in contacts.parameters if p.name == "limit").schema_ == {"type": "integer"}

    merged = {a.id: a for a in classify(contact_actions(), result.actions)}
    # the web app's POST /api/v1/contacts is the documented POST /contacts
    assert merged["contacts_create"].visibility == "both"
    assert merged["contacts_create"].replay_hints["private_endpoint"]["path"] == "/api/v1/contacts"
    assert "create_contact" not in merged
    assert merged["list_contacts_lists"].visibility == "private"


def test_llm_same_as_makes_both_and_survives_a_second_run():
    public = [*contact_actions(), action("lists_get_all", "GET", "/contacts/lists")]
    captured = run(public=public).actions
    lists = next(a for a in captured if a.id == "list_contacts_lists")
    lists.replay_hints["same_as"] = "lists_get_all"
    first = classify(public, captured)
    assert next(a for a in first if a.id == "lists_get_all").visibility == "both"
    # next run: the public part of the catalog (with its `both` actions) goes in again
    again = classify([a for a in first if a.visibility != "private"], [])
    assert next(a for a in again if a.id == "lists_get_all").visibility == "both"


def test_new_capture_replaces_the_old_one_for_the_same_endpoint():
    old = run().actions
    new = [a.model_copy(update={"id": "list_contact_lists", "name": "new name"}) for a in old if a.method == "GET"]
    merged = merge_private(old, new[:1])
    assert len(merged) == len(old)
    assert sum(1 for a in merged if (a.method, a.path) == (new[0].method, new[0].path)) == 1
    assert any(a.id == "list_contact_lists" for a in merged)
    # an endpoint a new, smaller run calls noise stays: only "start fresh" removes what was found
    noisy = next(a for a in old if a.id == "get_stats_overview")
    merged = merge_private(old, [], {endpoint_key(noisy.method, noisy.base_url, noisy.path)})
    assert "get_stats_overview" in {a.id for a in merged} and len(merged) == len(old)


def test_no_api_calls_gives_no_actions():
    result = run(entries=[entry("GET", "https://app.acme.test/", content_type="text/html")])
    assert result.actions == [] and result.calls_total == 1 and result.calls_kept == 0


# -- redaction ----------------------------------------------------------------------


def test_capture_is_redacted():
    result = run()
    text = json.dumps(result.captures)
    for secret in ("fake-session-cookie-123456", "csrf-fake-987654", "@example.com", "Jane Roe"):
        assert secret not in text
    capture = result.captures["get_contacts"]
    sample = capture["samples"][0]
    assert "cookie" not in sample["request"]["headers"]
    assert sample["request"]["headers"]["x-csrf-token"] == "***"
    contacts = sample["response"]["body"]["contacts"]
    assert len(contacts) == 4 and contacts[-1] == "... 3 more"  # long lists are cut
    assert contacts[0] == {"id": 0, "email": "***", "name": "***"}
    held = result.captures["create_contact"]["samples"][0]
    assert held["sent"] is False and held["response"] is None


def test_redact_values_and_urls():
    assert redact_value({"token": "abc", "count": 3, "phone": "+55 11 99999-0000"}) == {
        "token": "***",
        "count": 3,
        "phone": "***",
    }
    assert redact_value("eyJhbGciOi.eyJzdWIiOi.sig") == "***"
    # everything inside a sensitive object is hidden, whatever its own keys are
    assert redact_value({"address": {"locality": "Springfield", "street": "Main St 1", "zip": 12345}, "ok": True}) == {
        "address": {"locality": "***", "street": "***", "zip": "***"},
        "ok": True,
    }
    assert redact_value({"owner": [{"id": 7, "active": True}]}) == {"owner": [{"id": "***", "active": True}]}
    assert redact_value({"city": "Springfield", "zipCode": "01000"}) == {"city": "***", "zipCode": "***"}
    link = "https://apps.acme.test/open?x=1#t=209579ab12cd34ef56gh78ij90kl12mn34"
    assert redact_value({"redirectLink": link})["redirectLink"] == "https://apps.acme.test/open?x=1#t=***"
    assert redact_value("Sent to jane@example.com today") == "Sent to *** today"
    assert (
        redact_url("https://a.test/array/phc_nQp2LHBNr2FYxDzLpDmYVN7NraM2/config") == "https://a.test/array/***/config"
    )
    assert redact_url("https://a.test/x?type=contact&email=a%40b.co&id=123") == (
        "https://a.test/x?type=contact&email=***&id=***"
    )
    # paging stays readable; ids, emails and long numbers in other keys do not
    assert redact_url("https://a.test/lists?limit=50&offset=0&sort=desc&phone=5511999990000") == (
        "https://a.test/lists?limit=50&offset=0&sort=desc&phone=***"
    )


def test_an_item_name_stays_but_a_person_name_does_not():
    """A reader must see which list a replay used; a person's name is personal data."""
    lists = {"lists": [{"id": 2, "name": "Sua primeira lista", "folderId": 1}], "count": 1}
    assert redact_value(lists) == lists
    assert redact_value({"id": 0, "email": "jane@example.com", "name": "Jane Roe"}) == {
        "id": 0,
        "email": "***",
        "name": "***",
    }
    person = {"firstName": "Jane", "lastName": "Roe", "fullName": "Jane Roe", "userName": "jroe", "name": "Jane"}
    assert set(redact_value(person).values()) == {"***"}
    assert redact_value({"attributes": {"FIRSTNAME": "Eduardo", "LASTNAME": "Silva"}}) == {
        "attributes": {"FIRSTNAME": "***", "LASTNAME": "***"}
    }


def test_evidence_scan_passes_clean_captures_and_catches_leaks(tmp_path):
    for action_id, capture in run().captures.items():
        (tmp_path / f"{action_id}.json").write_text(json.dumps(capture))
    assert scan_evidence(tmp_path) == []

    # break it on purpose: a cookie header, an email, a raw csrf token
    bad = run().captures["get_contacts"]
    bad["samples"][0]["request"]["headers"] |= {"cookie": "sid=1", "x-csrf-token": "raw"}
    bad["samples"][0]["response"]["body"]["owner"] = "boss@example.com"
    (tmp_path / "leak.json").write_text(json.dumps(bad))
    problems = scan_evidence(tmp_path)
    assert any("cookie header" in p for p in problems)
    assert any("x-csrf-token is not redacted" in p for p in problems)
    assert any("email" in p for p in problems)
    (tmp_path / "token.json").write_text(json.dumps({**bad, "samples": [], "note": "k" * 20 + "1234567890" * 3}))
    assert any("token.json: looks like long token" in p for p in scan_evidence(tmp_path))


@pytest.mark.parametrize(
    "value, leak",
    [
        ("ecommerce_get_the_iso4217_compliant_display_currency_code_for_your_brevo_account", False),  # an action id
        ("session_a8f3k29dk3m2_x9d8f7g6h5j4_q1w2e3r4t5y6", True),  # short parts, but digits in many of them
        ("tok_" + "a1b2c3d4e5" * 5, True),  # a long random part
        ("k" * 20 + "1234567890" * 3, True),
    ],
)
def test_evidence_scan_tells_long_names_from_tokens(tmp_path, value, leak):
    (tmp_path / "x.json").write_text(json.dumps({"redacted": True, "action_id": value}))
    assert any("long token" in p for p in scan_evidence(tmp_path)) is leak


def test_evidence_scan_does_not_flag_long_ids_or_urls(tmp_path):
    capture = {
        "redacted": True,
        "action_id": "get_realtime_wizard_status_transactional_app_backend_sms",
        "samples": [{"request": {"url": "https://crm.acme.test/crm/backend/object-config/attribute-group-view"}}],
    }
    (tmp_path / "ok.json").write_text(json.dumps(capture))
    assert scan_evidence(tmp_path) == []


# -- LLM ----------------------------------------------------------------------------


def test_llm_answer_is_checked_and_never_sees_values():
    public = [*contact_actions(), action("lists_get_all", "GET", "/contacts/lists")]
    endpoints = group(api_exchanges(acme_app(), "https://acme.test"))
    sent = []

    def openai(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        items = json.loads(json.loads(request.content)["messages"][1]["content"])["endpoints"]
        answers = []
        for item in items:
            same_as = None
            if item["url"].endswith("/{contactId}/lists"):
                same_as = "lists_get_all"  # a real candidate, same method: kept
            if item["url"].endswith("/stats/overview"):
                same_as = "contacts_delete"  # not a candidate: dropped
            answers.append(
                {
                    "index": item["index"],
                    "id": "List Contact Lists!" if same_as == "lists_get_all" else f"op_{item['index']}",
                    "name": "Name",
                    "description": "Does a thing.",
                    "category": "Contacts",
                    "business": "toggle" not in item["url"],
                    "same_as": same_as,
                }
            )
        content = json.dumps({"endpoints": answers})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client = httpx.Client(transport=httpx.MockTransport(openai))
    out, named_by = describe_with_llm(endpoints, public, OpenAIClient("sk-test", "model-x", client))
    assert named_by == "llm:openai:model-x"
    by_url = {f"{e.base_url}{e.path}": d for e, d in zip(endpoints, out, strict=True)}
    lists = by_url["https://app.acme.test/api/v1/contacts/{contactId}/lists"]
    assert lists.id == "list_contact_lists" and lists.same_as == "lists_get_all" and lists.category == "contacts"
    assert by_url["https://reports.acme.test/backend/stats/overview"].same_as is None
    assert by_url["https://app.acme.test/api/v1/feature-toggles"].business is False

    prompt = sent[0].content.decode()
    for value in ("example.com", "Jane", "fake-session-cookie", "csrf-fake", '"desc"'):
        assert value not in prompt
    assert sent[0].headers["authorization"] == "Bearer sk-test"


def test_llm_failure_falls_back_to_rules():
    endpoints = group(api_exchanges(acme_app(), "https://acme.test"))
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    out, _ = describe_with_llm(endpoints, [], OpenAIClient("sk-test", "model-x", client))
    rules, _ = describe_with_rules(endpoints, [])
    assert [d.id for d in out] == [d.id for d in rules]


def test_candidates_are_related_public_actions():
    public = [*contact_actions(), action("senders_list", "GET", "/senders")]
    endpoint = next(e for e in group(api_exchanges(acme_app(), "https://acme.test")) if e.path.endswith("/lists"))
    ids = [a.id for a in candidates(endpoint, public)]
    assert "contacts_get" in ids and "senders_list" not in ids


def test_description_type():
    assert Description("a", "A", "", "x", True).same_as is None


def test_the_owners_name_is_hidden_everywhere():
    me = {"email": "jdoe1987@example.com", "organizationName": "Doe Studio", "plan": "free"}
    page = {"slug": "jdoe1987-workspace", "page_title": "Welcome Doe Studio!", "listName": "Newsletter"}
    entries = [
        entry("GET", "https://app.acme.test/api/me", response=me),
        entry("GET", "https://app.acme.test/api/pages/home", response=page),
        entry("GET", "https://app.acme.test/api/search?owner=jdoe1987", response={"count": 1}),
    ]
    text = json.dumps(run(entries=entries).captures)
    assert "jdoe1987" not in text and "Doe Studio" not in text and "doe studio" not in text.lower()
    assert '"plan": "free"' in text  # other data stays readable


def test_old_captures_get_new_rules_on_export():
    old = {"samples": [{"request": {"body": None}, "response": {"body": {"address": {"locality": "Springfield"}}}}]}
    assert redact_again(old)["samples"][0]["response"]["body"] == {"address": {"locality": "***"}}
    cut = redact_value({"items": list(range(10))})
    assert cut == {"items": [0, 1, 2, "... 7 more"]} and redact_value(cut) == cut  # the same twice


# -- control values in the request body ------------------------------------------------


def bulk_call(body: dict) -> Exchange:
    return Exchange("POST", "https://app.acme.test/web/actions", {}, body, "application/json", 200, {}, {"ok": True})


def test_control_values_of_a_write_become_examples_personal_values_never():
    from agentcatalog.discovery.endpoints import group, to_action

    calls = [
        bulk_call(
            {
                "action": "CONTACT_DELETE",
                "searchBy": "",
                "ids": [14],
                "mode": "bulk",
                "filter": {"sort": "created_at"},
                "firstName": "maria",  # a personal key: never
                "listName": "newsletter",  # typed by the user: never
                "workspace": "ownerco",  # the owner's own word (personal_values): never
                "note": "Call Maria",  # free text: never
                "searchTerm": "maria",  # typed: never
                "team": "Sales",  # capitalized: can be a name
                "since": "2026-12-19",  # a date: never
            }
        ),
        bulk_call({"action": "CONTACT_BLACKLIST", "searchBy": "", "ids": [15, 16], "mode": "bulk"}),
    ]
    (endpoint,) = group(calls)
    created = to_action(endpoint, "contacts_bulk", "Bulk", "", "contacts", "ref", hide={"OwnerCo"})
    props = created.request_body.content["application/json"]["properties"]
    assert props["action"]["examples"] == ["CONTACT_BLACKLIST", "CONTACT_DELETE"]
    assert props["searchBy"]["examples"] == [""]
    assert props["mode"]["examples"] == ["bulk"]
    assert props["filter"]["properties"]["sort"]["examples"] == ["created_at"]
    for key in ("firstName", "listName", "workspace", "note", "searchTerm", "team", "since", "ids"):
        assert "examples" not in props[key], key
    assert "maria" not in created.model_dump_json() and "ownerco" not in created.model_dump_json()
    # what the LLM sees to name the action stays value-free
    assert "CONTACT_DELETE" not in json.dumps(endpoint.outline())


@pytest.mark.parametrize(
    ("value", "kept"),
    [
        ("CONTACT_DELETE", True),
        ("draft", True),
        ("created_at", True),
        ("email-campaign", True),
        ("", True),
        ("Maria", False),
        ("Maria Silva", False),
        ("v2", True),
        ("a1b2c3d4", False),  # a token
        ("user12345", False),  # an id
        ("x" * 41, False),
    ],
)
def test_what_counts_as_a_control_value(value, kept):
    from agentcatalog.discovery.schema_infer import is_control_value

    assert is_control_value(value) is kept


def test_an_endpoint_seen_before_keeps_its_id_when_the_llm_names_it_again():
    """The replays point at `get_contacts_settings`: a new HAR must not rename it `get_contact_settings`."""
    web = {"base_url": "https://contacts.acme.test", "visibility": "private"}
    old = [action("get_contacts_settings", "GET", "/settings", **web)]
    renamed = action(
        "get_contact_settings",
        "GET",
        "/settings",
        sources=[Source(kind="capture", ref=evidence_ref("acme", "get_contact_settings"))],
        **web,
    )
    brand_new = action("create_view", "POST", "/view", **web)
    result = PrivateResult(
        actions=[renamed, brand_new],
        captures={"get_contact_settings": {"action_id": "get_contact_settings"}, "create_view": {}},
    )
    keep_ids(old, result, "acme")
    assert [a.id for a in result.actions] == ["get_contacts_settings", "create_view"]
    assert renamed.sources[0].ref == evidence_ref("acme", "get_contacts_settings")
    assert result.captures["get_contacts_settings"]["action_id"] == "get_contacts_settings"
    assert "get_contact_settings" not in result.captures


def test_a_post_that_only_reads_is_a_read():
    from agentcatalog.discovery.endpoints import infer_effect

    assert infer_effect("POST", "/segment/count") == "read"
    assert infer_effect("POST", "/segment/paginated_count", {"fe_query"}) == "read"
    assert infer_effect("POST", "/api/email/logs", {"startDate", "endDate", "page", "limit"}) == "read"
    assert infer_effect("POST", "/contacts/search/{id}") == "read"
    assert infer_effect("POST", "/view", {"name", "config", "query"}) == "write"
    assert infer_effect("POST", "/contact/backend/actions", {"action", "ids", "searchBy"}) == "write"
    assert infer_effect("PATCH", "/settings/query") == "write"  # only POST is read this way
    assert infer_effect("GET", "/x") == "read" and infer_effect("DELETE", "/x/{id}") == "delete"


def test_a_new_endpoint_with_a_taken_name_gets_a_new_id_and_the_old_one_keeps_its_capture():
    """billing and billing-v2 both answer "get organization currency": the old action keeps its id."""
    old = [action("get_currency", "GET", "/currency", base_url="https://billing.acme.test", visibility="private")]
    new = action(
        "get_currency",
        "GET",
        "/v2/currency",
        base_url="https://billing-v2.acme.test",
        visibility="private",
        sources=[Source(kind="capture", ref=evidence_ref("acme", "get_currency"))],
    )
    result = PrivateResult(actions=[new], captures={"get_currency": {"action_id": "get_currency"}})
    keep_ids(old, result, "acme")
    assert new.id == "get_currency_2" and new.sources[0].ref == evidence_ref("acme", "get_currency_2")
    assert set(result.captures) == {"get_currency_2"}
    merged = merge_private(old, result.actions)
    assert {a.id: a.base_url for a in merged} == {
        "get_currency": "https://billing.acme.test",
        "get_currency_2": "https://billing-v2.acme.test",
    }
