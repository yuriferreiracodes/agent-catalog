"""First start with an empty database: load the committed catalogs and their evidence.

A reviewer who clones the repo and runs `docker compose up` should see the catalog at once, with
the capture of each private action, the replay records and the last verification, without running
a discovery first. This runs only when the database has no catalog at all, so it never overwrites
a discovery the user ran; a new discovery then makes a new version as usual.

Everything loaded here is already redacted (it is what the repo holds); nothing is fetched.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from agentcatalog.catalog.repository import CatalogRepository
from agentcatalog.catalog.store import CatalogStore
from agentcatalog.catalog.sync import import_catalog
from agentcatalog.discovery.evidence import CaptureRepository
from agentcatalog.replay.service import ReplayRecord, ReplayRepository
from agentcatalog.verify.service import VerificationRepository

log = logging.getLogger(__name__)


@dataclass
class Seeded:
    product: str
    actions: int
    captures: int
    replays: int
    verification: bool


async def seed_if_empty(
    catalog_dir: Path,
    evidence_dir: Path,
    catalog: CatalogRepository,
    captures: CaptureRepository,
    replays: ReplayRepository,
    verifications: VerificationRepository,
) -> list[Seeded]:
    if await catalog.products():
        return []  # the user's own data wins: never import over it
    done = []
    for folder in sorted(p for p in catalog_dir.glob("*") if p.is_dir()):
        store = CatalogStore(folder)
        if not store.exists():
            continue
        version, _ = await import_catalog(catalog, store)
        product = version.product
        evidence = evidence_dir / folder.name
        found = {p.stem: json.loads(p.read_text()) for p in sorted((evidence / "captures").glob("*.json"))}
        await captures.save(product, found)
        records = [
            ReplayRecord.model_validate_json(p.read_text()) for p in sorted((evidence / "replays").glob("*.json"))
        ]
        for record in records:
            await replays.save(record)
        report = folder / "verification" / "report.json"
        if report.exists():
            # dated like the committed catalog, not "just now": it was not downloaded again on this start
            made = version.meta.generated_at
            await verifications.save(product, version.version, json.loads(report.read_text()), created_at=made)
        done.append(Seeded(product, version.counts.get("total", 0), len(found), len(records), report.exists()))
        log.info("seeded %s from the repository: %s", product, done[-1])
    return done
