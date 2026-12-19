"""Redacted captures: stored in MongoDB by a run, written to `evidence/<product>/captures/`
by `agentcatalog export` (the files we commit).

Only redacted captures are ever stored. The raw HAR never leaves memory.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.catalog.model import Action

CAPTURES = "captures"


class CaptureRepository:
    def __init__(self, db: AsyncDatabase):
        self.items = db[CAPTURES]

    async def ensure_indexes(self) -> None:
        await self.items.create_index([("product", 1), ("action_id", 1)], unique=True)

    async def save(self, product: str, captures: dict[str, dict[str, Any]]) -> None:
        for action_id, capture in captures.items():
            await self.items.replace_one(
                {"product": product, "action_id": action_id},
                {"product": product, "action_id": action_id, "capture": capture},
                upsert=True,
            )

    async def get(self, product: str, action_ids: list[str]) -> dict[str, dict[str, Any]]:
        cursor = self.items.find({"product": product, "action_id": {"$in": action_ids}})
        return {doc["action_id"]: doc["capture"] async for doc in cursor}


def capture_ids(actions: list[Action]) -> list[str]:
    """Capture file names the actions point to (`evidence/<product>/captures/<id>.json`)."""
    return sorted({Path(s.ref).stem for a in actions for s in a.sources if s.kind == "capture"})


def write_evidence(directory: Path, captures: dict[str, dict[str, Any]]) -> int:
    """One file per capture; files of captures that no action uses any more are removed."""
    directory.mkdir(parents=True, exist_ok=True)
    for stale in directory.glob("*.json"):
        if stale.stem not in captures:
            stale.unlink()
    for action_id, capture in captures.items():
        (directory / f"{action_id}.json").write_text(json.dumps(capture, indent=2, ensure_ascii=False) + "\n")
    return len(captures)
