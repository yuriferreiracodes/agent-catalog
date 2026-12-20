from agentcatalog.catalog.classify import classify, path_signature
from agentcatalog.catalog.model import Source

from .factories import action, contact_actions


def captured(action_id: str, method: str, path: str):
    return action(
        action_id,
        method,
        path,
        base_url="https://app.acme.test",
        auth=["session"],
        sources=[Source(kind="capture", ref=f"evidence/captures/{action_id}.json")],
        replay_hints={"csrf_header": "X-Csrf-Token"},
    )


def test_path_signature_ignores_param_names_case_and_trailing_slash():
    assert path_signature("/Contacts/{identifier}/") == path_signature("/contacts/{id}") == "/contacts/{}"


def test_public_only_stays_public():
    result = classify(contact_actions(), [])
    assert {a.visibility for a in result} == {"public"}


def test_private_call_to_a_documented_endpoint_makes_it_both():
    private = [captured("web_get_contact", "GET", "/api/v3/contacts/{contactId}")]
    result = {a.id: a for a in classify(contact_actions(), private)}

    both = result["contacts_get"]
    assert both.visibility == "both"
    assert [s.kind for s in both.sources] == ["openapi", "capture"]
    assert both.replay_hints["private_endpoint"] == {
        "base_url": "https://app.acme.test",
        "path": "/api/v3/contacts/{contactId}",
    }
    assert "web_get_contact" not in result  # folded into the public action, not listed twice


def test_unknown_private_call_is_private():
    private = [captured("web_duplicate_campaign", "POST", "/api/campaigns/{id}/duplicate")]
    result = {a.id: a for a in classify(contact_actions(), private)}
    assert result["web_duplicate_campaign"].visibility == "private"


def test_same_path_but_other_method_does_not_match():
    private = [captured("web_patch_contact", "PATCH", "/contacts/{id}")]
    result = {a.id: a for a in classify(contact_actions(), private)}
    assert result["web_patch_contact"].visibility == "private"
    assert result["contacts_get"].visibility == "public"


def test_prefix_match_needs_a_path_boundary():
    # "/mycontacts" must not match the documented "/contacts"
    private = [captured("web_mycontacts", "POST", "/mycontacts")]
    result = {a.id: a for a in classify(contact_actions(), private)}
    assert result["web_mycontacts"].visibility == "private"
    assert result["contacts_create"].visibility == "public"


def test_private_id_never_shadows_a_public_id():
    private = [captured("contacts_create", "POST", "/web/import")]
    ids = [a.id for a in classify(contact_actions(), private)]
    assert len(ids) == len(set(ids))
    assert "private_contacts_create" in ids


def test_inputs_are_not_changed():
    public, private = contact_actions(), [captured("web_get_contact", "GET", "/contacts/{id}")]
    classify(public, private)
    assert {a.visibility for a in public} == {"public"}
    assert len(public[1].sources) == 1


# -- the code checks the LLM's `same_as` ----------------------------------------------


def answer(*fields: str) -> dict:
    from agentcatalog.catalog.model import Response

    schema = {"type": "object", "properties": {f: {"type": "string"} for f in fields}}
    return {"200": Response(description="ok", content={"application/json": schema})}


def web(action_id: str, method: str, path: str, same_as: str | None = None, effect: str | None = None, **extra):
    hints = {"same_as": same_as} if same_as else {}
    found = captured(action_id, method, path).model_copy(update={"replay_hints": hints, **extra})
    return found.model_copy(update={"effect": effect}) if effect else found


def test_a_search_sent_with_post_never_becomes_a_create():
    """`/segment/query` is a read; the LLM said it is the public "create segment" (POST /segments)."""
    public = [action("segments_create", "POST", "/segments")]
    private = [web("search_segments", "POST", "/segment/query", same_as="segments_create", effect="read")]
    result = {a.id: a for a in classify(public, private)}
    assert result["segments_create"].visibility == "public"
    assert result["search_segments"].visibility == "private"


def test_reads_whose_answers_share_no_field_are_not_the_same():
    public = [action("ecommerce_categories", "GET", "/categories", responses=answer("categories", "count"))]
    private = [web("event_categories", "GET", "/categories", same_as="ecommerce_categories", responses=answer("data"))]
    result = {a.id: a for a in classify(public, private)}
    assert result["ecommerce_categories"].visibility == "public"
    assert result["event_categories"].visibility == "private"


def test_one_web_app_endpoint_per_public_action_the_best_wins():
    """Seven web app calls about "account" were folded into GET /account: now one is kept, the best one."""
    public = [action("get_account", "GET", "/account", responses=answer("email", "plan", "companyName"))]
    private = [
        web("analytics_account", "GET", "/analytics/account", same_as="get_account", responses=answer("plan")),
        web("account_info", "GET", "/user/account", same_as="get_account", responses=answer("email", "plan")),
        web("forms_account", "GET", "/forms/account", same_as="get_account", responses=answer("timezone")),
    ]
    result = {a.id: a for a in classify(public, private)}
    assert result["get_account"].visibility == "both"
    assert result["get_account"].replay_hints["private_endpoint"]["path"] == "/user/account"  # 2 shared fields
    assert {i for i, a in result.items() if a.visibility == "private"} == {"analytics_account", "forms_account"}


def test_one_public_action_per_web_app_endpoint():
    public = [
        action("all_pipelines", "GET", "/crm/pipeline/details/all", responses=answer("id", "name", "stages")),
        action("pipeline", "GET", "/crm/pipeline/details", responses=answer("id", "name", "stages")),
    ]
    private = [
        web("pipelines_a", "GET", "/crm/backend/pipeline/details", same_as="all_pipelines"),
        web("pipelines_b", "GET", "/crm/backend/pipeline/details", same_as="pipeline"),
    ]
    result = {a.id: a for a in classify(public, private)}
    assert result["pipeline"].visibility == "both"  # more shared path words
    assert result["all_pipelines"].visibility == "public"
    # the other capture of the same endpoint is the same action: folded too, not listed twice
    assert "pipelines_a" not in result and len(result["pipeline"].sources) == 3


def test_a_both_action_from_an_earlier_run_keeps_its_endpoint():
    old = action(
        "contacts_get",
        "GET",
        "/contacts/{identifier}",
        visibility="both",
        sources=[Source(kind="capture", ref="evidence/captures/old.json")],
        replay_hints={"private_endpoint": {"base_url": "https://app.acme.test", "path": "/web/contacts/{id}"}},
    )
    private = [web("other_contact_call", "GET", "/crm/contacts/{id}", same_as="contacts_get")]
    result = {a.id: a for a in classify([old], private)}
    assert result["contacts_get"].replay_hints["private_endpoint"]["path"] == "/web/contacts/{id}"
    assert result["other_contact_call"].visibility == "private"
