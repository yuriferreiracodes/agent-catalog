"""Move a catalog between JSON files (what we commit and hand in) and MongoDB (what
the app uses).

* import: files -> a new version in MongoDB (no new version if nothing changed);
* export: a version in MongoDB -> files. The exported `catalog.json` says which
  version and content hash it came from, so files and database can be compared.

Export then import gives the same content hash, so the round trip makes no new version.
"""

from __future__ import annotations

from agentcatalog.catalog.repository import CatalogRepository, CatalogVersion
from agentcatalog.catalog.store import CatalogStore


async def import_catalog(repo: CatalogRepository, store: CatalogStore) -> tuple[CatalogVersion, bool]:
    if not store.exists():
        raise FileNotFoundError(f"no catalog.json in {store.dir}")
    return await repo.save(store.meta(), store.load_all(), source="import")


async def export_catalog(
    repo: CatalogRepository, product: str, store: CatalogStore, version: int | None = None
) -> CatalogVersion:
    found, actions = await repo.load_all(product, version)
    store.save(found.meta, actions)
    return found
