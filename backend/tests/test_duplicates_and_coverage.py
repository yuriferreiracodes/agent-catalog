from agentcatalog.verify.duplicates import find_duplicates
from agentcatalog.verify.openapi_diff import verify
from agentcatalog.verify.report import render_markdown, to_dict

from .factories import action
from .test_verify_catches_mismatches import SPEC, by_id, catalog


def kinds(actions):
    return sorted((d.kind, d.is_error) for d in find_duplicates(actions))


def test_clean_actions_have_no_duplicates():
    assert find_duplicates(catalog()) == []


def test_same_id():
    assert ("same_id", True) in kinds([action("a", "GET", "/x"), action("a", "GET", "/y", name="other")])


def test_same_endpoint_ignores_parameter_names():
    found = find_duplicates([action("a", "GET", "/contacts/{id}"), action("b", "GET", "/Contacts/{identifier}/")])
    assert [(d.kind, d.key, d.action_ids) for d in found if d.kind == "same_endpoint"] == [
        ("same_endpoint", "GET https://api.acme.test/v3/contacts/{}", ["a", "b"])
    ]


def test_same_path_on_two_hosts_is_two_endpoints():
    def private(action_id, host):
        return action(action_id, "GET", "/plan", visibility="private", base_url=f"https://{host}.acme.test")

    assert ("same_endpoint", True) not in kinds([private("a", "meetings"), private("b", "phone")])
    assert ("same_endpoint", True) in kinds([private("a", "meetings"), private("b", "meetings")])


def test_same_name_on_different_endpoints_is_only_a_warning():
    acts = [action("a", "GET", "/x", name="List items"), action("b", "GET", "/y", name="list items ")]
    assert kinds(acts) == [("same_name", False)]
    report = verify([], [])
    report.duplicates = find_duplicates(acts)
    assert report.ok  # warnings do not fail the check


def test_coverage_by_category():
    acts = catalog()
    acts.remove(by_id(acts, "get_folders"))  # folders: 1 official, 0 matched
    by_id(acts, "delete_contact").name = "Remove contact"  # contacts: 3 matched, 2 exact
    data = to_dict(verify(acts, [("https://x/spec.json", SPEC)]), acts, ["https://x/spec.json"])

    assert data["ok"] is False
    assert data["summary"]["coverage_percent"] == 50.0  # 2 exact of 4 official
    assert data["by_category"]["contacts"] == {
        "official": 3,
        "matched": 3,
        "exact": 2,
        "missing": 0,
        "coverage_percent": 66.7,
    }
    assert data["by_category"]["folders"]["missing"] == 1

    md = render_markdown(data)
    assert "**Result: FAIL**" in md
    assert "| contacts | 3 | 3 | 2 | 0 | 66.7% |" in md
    assert "GET /folders" in md


def test_operation_declared_in_two_official_documents_is_counted_once():
    report = verify(catalog(), [("https://x/a.json", SPEC), ("https://x/b.json", SPEC)])
    assert report.ok
    assert report.official_ops == 4
    assert len(report.official_repeats) == 4


def test_each_action_is_checked_against_the_spec_it_came_from():
    """Two specs declare the same operation with other words: the action is compared with its own source."""
    import copy

    from agentcatalog.catalog.model import Source

    other = copy.deepcopy(SPEC)
    for item in other["paths"].values():
        for op in item.values():
            if isinstance(op, dict) and "summary" in op:
                op["summary"] = "written another way"
    acts = catalog()
    for a in acts:
        a.sources = [Source(kind="openapi", ref="https://x/b.json"), *a.sources]  # copied from b.json
    assert verify(acts, [("https://x/a.json", other), ("https://x/b.json", SPEC)]).ok
    # the same catalog, said to be copied from a.json, does not match a.json
    for a in acts:
        a.sources = [Source(kind="openapi", ref="https://x/a.json")]
    report = verify(acts, [("https://x/a.json", other), ("https://x/b.json", SPEC)])
    assert not report.ok and any(m.where == "summary" for m in report.mismatches)


def test_an_operation_only_in_the_second_spec_is_still_required():
    import copy

    extra = copy.deepcopy(SPEC)
    extra["paths"] = {"/sms": {"post": {"summary": "Send an SMS", "responses": {"201": {"description": "sent"}}}}}
    report = verify(catalog(), [("https://x/a.json", SPEC), ("https://x/b.json", extra)])
    assert report.official_ops == 5 and report.missing == ["POST /sms"]
