"""Read/write the catalog on disk.

Layout (all committed, none of it secret), one folder per product:

    catalog/
      <product>/
        catalog.json          meta + one summary line per action (what an agent searches)
        actions/<id>.json     full action: params, request/response schemas, sources, replay
        verification/        reports from `agentcatalog verify`
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agentcatalog.catalog.model import Action, AuthMethod, CatalogMeta, count_by_visibility, product_slug
from agentcatalog.settings import get_settings


def now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def catalog_root() -> Path:
    return get_settings().catalog_dir


def product_dirs(root: Path | None = None) -> list[Path]:
    """Every product folder that holds a catalog."""
    root = root or catalog_root()
    return sorted(p.parent for p in root.glob("*/catalog.json"))


class CatalogStore:
    """Files of ONE product's catalog."""

    def __init__(self, directory: Path):
        self.dir = directory
        self.actions_dir = self.dir / "actions"

    @classmethod
    def for_product(cls, product: str, root: Path | None = None) -> CatalogStore:
        return cls((root or catalog_root()) / product_slug(product))

    # -- write ----------------------------------------------------------------
    def save(self, meta: CatalogMeta, actions: list[Action]) -> None:
        self.actions_dir.mkdir(parents=True, exist_ok=True)
        keep = {f"{a.id}.json" for a in actions}
        for stale in self.actions_dir.glob("*.json"):
            if stale.name not in keep:
                stale.unlink()
        for action in actions:
            self.save_action(action)
        meta = meta.model_copy(update={"counts": count_by_visibility(actions)})
        index = {
            "meta": meta.model_dump(),
            # sorted by id: the file does not change when only the order of actions does
            "actions": [a.summary().model_dump() for a in sorted(actions, key=lambda a: a.id)],
        }
        (self.dir / "catalog.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n")

    def save_action(self, action: Action) -> None:
        self.actions_dir.mkdir(parents=True, exist_ok=True)
        path = self.actions_dir / f"{action.id}.json"
        path.write_text(
            json.dumps(action.model_dump(by_alias=True, exclude_none=True), indent=2, ensure_ascii=False) + "\n"
        )

    # -- read -----------------------------------------------------------------
    def exists(self) -> bool:
        return (self.dir / "catalog.json").exists()

    def meta(self) -> CatalogMeta:
        return CatalogMeta.model_validate(json.loads((self.dir / "catalog.json").read_text())["meta"])

    def load_action(self, action_id: str) -> Action:
        path = self.actions_dir / f"{action_id}.json"
        if not path.resolve().is_relative_to(self.actions_dir.resolve()) or not path.exists():
            raise KeyError(action_id)
        return Action.model_validate_json(path.read_text())

    def load_all(self) -> list[Action]:
        return [Action.model_validate_json(p.read_text()) for p in sorted(self.actions_dir.glob("*.json"))]

    def auth_methods(self) -> list[AuthMethod]:
        return self.meta().auth_methods
