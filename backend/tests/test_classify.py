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
