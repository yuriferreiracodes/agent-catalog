"""`relink`: the both links of a saved catalog are checked again from the captures, offline."""

from agentcatalog.catalog.model import Response, Source
from agentcatalog.discovery.relink import relink

from .factories import action


def capture(endpoint: str, body=None, request_body=None, sent=True) -> dict:
    method, url = endpoint.split(" ", 1)
    sample = {"request": {"method": method, "url": url, "headers": {}, "body": request_body}, "sent": sent}
    if sent:
        sample["response"] = {"status": "200", "headers": "", "body": body}
    return {"endpoint": endpoint, "samples": [sample]}


def ref(name: str) -> Source:
    return Source(kind="capture", ref=f"evidence/acme/captures/{name}.json")


def answer(*fields: str) -> dict:
    schema = {"type": "object", "properties": {f: {"type": "string"} for f in fields}}
    return {"200": Response(description="ok", content={"application/json": schema})}


def test_wrong_links_are_taken_apart_and_good_ones_kept():
    create = action(
        "segments_create",
        "POST",
        "/segments",
        visibility="both",
        sources=[action().sources[0], ref("segment_count")],
        replay_hints={"private_endpoint": {"base_url": "https://segments.acme.test", "path": "/segment/count"}},
    )
    lists = action(
        "contacts_get_lists",
        "GET",
        "/contacts/lists",
        visibility="both",
        responses=answer("lists", "count"),
        sources=[action().sources[0], ref("web_lists"), ref("web_account")],
        replay_hints={"private_endpoint": {"base_url": "https://app.acme.test", "path": "/segment/lists"}},
    )
    duplicate = action(
        "list_segment_lists",
        "GET",
        "/segment/lists",
        base_url="https://app.acme.test",
        visibility="private",
        auth=["session"],
        sources=[ref("list_segment_lists")],
    )
    captures = {
        "segment_count": capture("POST https://segments.acme.test/segment/count", sent=False, request_body={"q": 1}),
        "web_lists": capture("GET https://app.acme.test/segment/lists", {"lists": [{"id": 1}], "count": 1}),
        "web_account": capture("GET https://app.acme.test/{id}/account", {"timezone": "x"}),
        "list_segment_lists": capture("GET https://app.acme.test/segment/lists", {"lists": []}),
    }
    result = relink([create, lists, duplicate], captures)
    found = {a.id: a for a in result.actions}

    assert found["segments_create"].visibility == "public"  # a count is not a create
    assert found["segment_count"].visibility == "private" and found["segment_count"].effect == "read"
    assert found["contacts_get_lists"].visibility == "both"
    assert found["contacts_get_lists"].replay_hints["private_endpoint"]["path"] == "/segment/lists"
    # the same endpoint is one action: the old duplicate is folded in, not listed twice
    assert "list_segment_lists" not in found
    # the other call is its own private action again, with the path value it needs
    account = found["web_account"]
    assert account.visibility == "private" and [p.name for p in account.parameters] == ["id"]
    assert set(result.rebuilt) >= {"segment_count", "web_account"}


def test_a_search_sent_with_post_becomes_a_read():
    search = action(
        "search_logs",
        "POST",
        "/api/email/logs",
        base_url="https://app.acme.test",
        visibility="private",
        auth=["session"],
        sources=[ref("search_logs")],
    )
    from agentcatalog.catalog.model import RequestBody

    search = search.model_copy(
        update={
            "request_body": RequestBody(
                content={"application/json": {"type": "object", "properties": {"page": {}, "limit": {}}}}
            )
        }
    )
    result = relink([search], {})
    assert result.actions[0].effect == "read" and result.effects == ["search_logs: write -> read"]
