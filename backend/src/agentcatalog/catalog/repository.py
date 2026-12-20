"""MongoDB storage for catalogs, with versions.

Collections:

* `catalog_versions`: one document per saved version of a product's catalog
  (number, source, time, counts, content hash, catalog metadata).
* `actions`: one document per action per version. Old versions are kept, so we can
  see what changed and go back.

Saving is idempotent: if the actions did not change (same content hash), no new
version is made. The newest version is the current one.

Action schemas are stored as normal documents. MongoDB 5+ accepts the `$recursive`
key used in nested schemas (checked with all Brevo actions: round trip is identical).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel
from pymongo import ASCENDING, DESCENDING, TEXT
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.catalog.model import (
    Action,
    ActionSummary,
    CatalogMeta,
    Replay,
    Visibility,
    count_by_visibility,
    product_slug,
)
from agentcatalog.catalog.store import now_iso

VERSIONS = "catalog_versions"
ACTIONS = "actions"
Source = Literal["discover", "capture", "import", "replay", "manual", "relink"]


class CatalogVersion(BaseModel):
    product: str  # slug
    version: int
    created_at: str
    source: Source
    content_hash: str
    counts: dict[str, int]
    meta: CatalogMeta


class VersionDiff(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[str]


class NotFound(LookupError):
    pass


def action_hash(action: Action) -> str:
    """What the action *is*. The replay result is not part of it: running an action must
    not create a new catalog version."""
    content = action.model_dump(by_alias=True, exclude_none=True, exclude={"replay"})
    canonical = json.dumps(content, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


CALL_FIELDS = {"method", "base_url", "path", "parameters", "request_body", "auth", "effect"}


def call_hash(action: Action) -> str:
    """What is sent when the action runs. A replay result stays valid while this is the same, even when the
    action's name, description or sources change (a second spec that documents it, a new capture)."""
    content = action.model_dump(by_alias=True, exclude_none=True, include=CALL_FIELDS)
    content["private_endpoint"] = action.replay_hints.get("private_endpoint")
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def catalog_hash(action_hashes: dict[str, str]) -> str:
    joined = "\n".join(f"{k}:{v}" for k, v in sorted(action_hashes.items()))
    return hashlib.sha256(joined.encode()).hexdigest()


class CatalogRepository:
    def __init__(self, db: AsyncDatabase):
        self.versions = db[VERSIONS]
        self.actions = db[ACTIONS]

    async def ensure_indexes(self) -> None:
        await self.versions.create_index([("product", ASCENDING), ("version", DESCENDING)], unique=True)
        await self.actions.create_index(
            [("product", ASCENDING), ("version", ASCENDING), ("action_id", ASCENDING)], unique=True
        )
        await self.actions.create_index([("product", ASCENDING), ("version", ASCENDING), ("visibility", ASCENDING)])
        await self.actions.create_index([("name", TEXT), ("description", TEXT), ("category", TEXT)], name="action_text")

    # -- write ------------------------------------------------------------------
    async def save(self, meta: CatalogMeta, actions: list[Action], source: Source) -> tuple[CatalogVersion, bool]:
        """Save a new version if the actions changed. Returns (version, created)."""
        ids = [a.id for a in actions]
        if len(ids) != len(set(ids)):
            raise ValueError("action ids must be unique inside a catalog")
        product = product_slug(meta.product)
        hashes = {a.id: action_hash(a) for a in actions}
        content_hash = catalog_hash(hashes)
        latest = await self.latest(product)
        if latest is not None and latest.content_hash == content_hash:
            return latest, False

        if latest is not None:
            actions = await self._keep_replays(product, latest.version, actions)
        if latest is not None:
            number = latest.version + 1
        else:
            # an empty database that loads committed files keeps their number (v26 stays v26), so an export
            # gives no diff and the UI shows the version the README talks about; anything else starts at 1
            number = meta.version if source == "import" and meta.version else 1
        counts = count_by_visibility(actions)
        version = CatalogVersion(
            product=product,
            version=number,
            created_at=now_iso(),
            source=source,
            content_hash=content_hash,
            counts=counts,
            meta=meta.model_copy(update={"version": number, "content_hash": content_hash, "counts": counts}),
        )
        # leftovers of an earlier save that crashed before writing its version document
        await self.actions.delete_many({"product": product, "version": number})
        if actions:
            await self.actions.insert_many([self._action_doc(product, number, a, hashes[a.id]) for a in actions])
        # the version document is written last: a crash before this line leaves
        # orphan actions that no version points to, never a version with missing actions
        await self.versions.insert_one(version.model_dump())
        return version, True

    async def _keep_replays(self, product: str, version: int, actions: list[Action]) -> list[Action]:
        """An action whose call did not change keeps its last replay result in the new version."""
        cursor = self.actions.find(
            {"product": product, "version": version, "action.replay.status": {"$ne": "not_run"}},
            {"action_id": 1, "action": 1},
        )
        replays = {}
        async for doc in cursor:
            old = Action.model_validate(doc["action"])
            replays[doc["action_id"]] = (call_hash(old), old.replay)
        kept = []
        for action in actions:
            found = replays.get(action.id)
            if found and found[0] == call_hash(action) and action.replay.status == "not_run":
                action = action.model_copy(update={"replay": found[1]})
            kept.append(action)
        return kept

    async def set_replay(self, product: str, version: int, action_id: str, replay: Replay) -> None:
        """The last replay result of an action, shown in the catalog (not part of its hash)."""
        await self.actions.update_one(
            {"product": product, "version": version, "action_id": action_id},
            {"$set": {"action.replay": replay.model_dump(exclude_none=True)}},
        )

    @staticmethod
    def _action_doc(product: str, version: int, action: Action, digest: str) -> dict[str, Any]:
        return {
            "product": product,
            "version": version,
            "action_id": action.id,
            "hash": digest,
            # flat copies for filters and text search
            "name": action.name,
            "description": action.description,
            "category": action.category,
            "visibility": action.visibility,
            "effect": action.effect,
            "action": action.model_dump(by_alias=True, exclude_none=True),
        }

    # -- read -------------------------------------------------------------------
    async def products(self) -> list[str]:
        return sorted(await self.versions.distinct("product"))

    async def latest(self, product: str) -> CatalogVersion | None:
        doc = await self.versions.find_one({"product": product}, {"_id": 0}, sort=[("version", DESCENDING)])
        return CatalogVersion.model_validate(doc) if doc else None

    async def get_version(self, product: str, version: int | None = None) -> CatalogVersion:
        if version is None:
            found = await self.latest(product)
        else:
            doc = await self.versions.find_one({"product": product, "version": version}, {"_id": 0})
            found = CatalogVersion.model_validate(doc) if doc else None
        if found is None:
            raise NotFound(f"no catalog version {version or 'latest'} for {product}")
        return found

    async def list_versions(self, product: str) -> list[CatalogVersion]:
        cursor = self.versions.find({"product": product}, {"_id": 0}).sort("version", DESCENDING)
        return [CatalogVersion.model_validate(doc) async for doc in cursor]

    async def search(
        self,
        product: str,
        version: int | None = None,
        visibility: Visibility | None = None,
        text: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ActionSummary]:
        number = (await self.get_version(product, version)).version
        query: dict[str, Any] = {"product": product, "version": number}
        if visibility:
            query["visibility"] = visibility
        if text:
            query["$text"] = {"$search": text}
        cursor = self.actions.find(query, {"action": 1, "_id": 0})
        cursor = cursor.sort([("score", {"$meta": "textScore"})]) if text else cursor.sort("action_id", ASCENDING)
        return [Action.model_validate(doc["action"]).summary() async for doc in cursor.skip(offset).limit(limit)]

    async def get_action(self, product: str, action_id: str, version: int | None = None) -> Action:
        number = (await self.get_version(product, version)).version
        doc = await self.actions.find_one({"product": product, "version": number, "action_id": action_id})
        if doc is None:
            raise NotFound(f"no action {action_id} in {product} v{number}")
        return Action.model_validate(doc["action"])

    async def load_all(self, product: str, version: int | None = None) -> tuple[CatalogVersion, list[Action]]:
        found = await self.get_version(product, version)
        cursor = self.actions.find({"product": product, "version": found.version}).sort("action_id", ASCENDING)
        return found, [Action.model_validate(doc["action"]) async for doc in cursor]

    async def diff(self, product: str, old: int, new: int) -> VersionDiff:
        async def hashes(version: int) -> dict[str, str]:
            await self.get_version(product, version)  # NotFound for a bad number
            cursor = self.actions.find({"product": product, "version": version}, {"action_id": 1, "hash": 1})
            return {doc["action_id"]: doc["hash"] async for doc in cursor}

        before, after = await hashes(old), await hashes(new)
        return VersionDiff(
            added=sorted(after.keys() - before.keys()),
            removed=sorted(before.keys() - after.keys()),
            changed=sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        )
