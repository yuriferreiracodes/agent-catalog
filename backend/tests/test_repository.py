import json

import pytest

from agentcatalog.catalog.repository import NotFound
from agentcatalog.catalog.store import CatalogStore
from agentcatalog.catalog.sync import export_catalog, import_catalog

from .factories import action, contact_actions, meta

pytestmark = pytest.mark.anyio


async def test_first_save_is_version_1(repo):
    version, created = await repo.save(meta(), contact_actions(), source="discover")
    assert (version.version, created, version.product) == (1, True, "acme")
    assert version.counts == {"total": 3, "public": 3}
    assert version.meta.version == 1 and version.meta.content_hash == version.content_hash


async def test_same_actions_do_not_make_a_new_version(repo):
    await repo.save(meta(), contact_actions(), source="discover")
    version, created = await repo.save(meta(), contact_actions(), source="import")
    assert (version.version, created) == (1, False)
    assert len(await repo.list_versions("acme")) == 1


async def test_import_into_an_empty_database_keeps_the_file_version(repo):
    """The seed loads the committed catalog (v26): it must stay v26, and the next change makes v27."""
    actions = contact_actions()
    v26, created = await repo.save(meta().model_copy(update={"version": 26}), actions, source="import")
    assert (v26.version, created, v26.meta.version) == (26, True, 26)
    actions.append(action("lists_create", "POST", "/lists"))
    v27, _ = await repo.save(meta(), actions, source="discover")
    assert v27.version == 27


async def test_a_discovery_into_an_empty_database_is_version_1_whatever_the_meta_says(repo):
    version, _ = await repo.save(meta().model_copy(update={"version": 26}), contact_actions(), source="discover")
    assert version.version == 1


async def test_a_change_makes_a_new_version_and_old_one_is_kept(repo):
    actions = contact_actions()
    await repo.save(meta(), actions, source="discover")
    actions[0] = actions[0].model_copy(update={"description": "new text"})
    actions.append(action("lists_create", "POST", "/lists"))
    v2, created = await repo.save(meta(), actions, source="discover")

    assert (v2.version, created) == (2, True)
    assert (await repo.get_action("acme", "contacts_create", version=1)).description == ""
    assert (await repo.get_action("acme", "contacts_create")).description == "new text"
    diff = await repo.diff("acme", 1, 2)
    assert (diff.added, diff.removed, diff.changed) == (["lists_create"], [], ["contacts_create"])


async def test_action_round_trip_is_exact(repo):
    actions = contact_actions()
    # recursive marker used by inlined OpenAPI schemas: MongoDB must keep it
    actions[0].request_body.content["application/json"]["properties"]["parent"] = {"$recursive": "#/x"}
    await repo.save(meta(), actions, source="discover")
    _, loaded = await repo.load_all("acme")
    assert [a.model_dump() for a in loaded] == [a.model_dump() for a in sorted(actions, key=lambda a: a.id)]


async def test_search_by_visibility_and_text(repo):
    actions = contact_actions() + [action("web_stats", "GET", "/api/stats", visibility="private", name="Show stats")]
    await repo.save(meta(), actions, source="discover")
    assert [s.id for s in await repo.search("acme", visibility="private")] == ["web_stats"]
    assert [s.id for s in await repo.search("acme", text="stats")] == ["web_stats"]
    assert len(await repo.search("acme")) == 4
    pages = [await repo.search("acme", limit=3, offset=o) for o in (0, 3)]  # a client reads page after page
    assert [len(p) for p in pages] == [3, 1] and len({s.id for p in pages for s in p}) == 4


async def test_unknown_things_raise_not_found(repo):
    with pytest.raises(NotFound):
        await repo.get_version("acme")
    await repo.save(meta(), contact_actions(), source="discover")
    with pytest.raises(NotFound):
        await repo.get_action("acme", "nope")
    with pytest.raises(NotFound):
        await repo.diff("acme", 1, 7)


async def test_duplicate_ids_are_refused(repo):
    with pytest.raises(ValueError, match="unique"):
        await repo.save(meta(), [action("a"), action("a")], source="discover")


async def test_leftovers_of_a_crashed_save_do_not_block_the_next_one(repo):
    await repo.actions.insert_one({"product": "acme", "version": 1, "action_id": "contacts_create"})
    version, created = await repo.save(meta(), contact_actions(), source="discover")
    assert (version.version, created) == (1, True)


async def test_import_export_round_trip(repo, tmp_path):
    source = CatalogStore.for_product("Acme", root=tmp_path / "in")
    source.save(meta(), contact_actions())
    v1, created = await import_catalog(repo, source)
    assert created

    target = CatalogStore.for_product("Acme", root=tmp_path / "out")
    await export_catalog(repo, "acme", target)
    for name in sorted(p.name for p in source.actions_dir.glob("*.json")):
        assert (source.actions_dir / name).read_text() == (target.actions_dir / name).read_text()
    exported = json.loads((target.dir / "catalog.json").read_text())["meta"]
    assert (exported["version"], exported["content_hash"]) == (1, v1.content_hash)

    # importing the export again changes nothing
    again, created = await import_catalog(repo, target)
    assert (again.version, created) == (1, False)


async def test_a_replay_stays_while_the_call_is_the_same(repo):
    """A second spec that documents the action adds a source: the replay result is still true."""
    from agentcatalog.catalog.model import Replay, Source

    passed = Replay(status="passed", by_fresh_agent=True, evidence="evidence/acme/replays/x.json")
    actions = [a.model_copy(update={"replay": passed}) for a in contact_actions()]
    await repo.save(meta(), actions, source="discover")

    again = contact_actions()  # a new discovery: no replay yet, one more source, one changed call
    again[0].sources.append(Source(kind="openapi", ref="https://acme.test/older.yml"))
    again[1] = again[1].model_copy(update={"path": "/v2/contacts/{identifier}"})
    v2, _ = await repo.save(meta(), again, source="discover")
    found = {a.id: a.replay.status for a in (await repo.load_all("acme", v2.version))[1]}
    assert found == {"contacts_create": "passed", "contacts_get": "not_run", "contacts_delete": "passed"}
