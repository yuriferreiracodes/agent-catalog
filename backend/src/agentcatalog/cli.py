"""Command line entry points.

uv run agentcatalog discover https://www.brevo.com [--spec URL] [--files-only]
uv run agentcatalog verify [--product brevo] [--spec URL]
uv run agentcatalog import [--product brevo]          # JSON files -> MongoDB (new version if changed)
uv run agentcatalog export [--product brevo] [--version N]
uv run agentcatalog versions [--product brevo]
uv run agentcatalog diff OLD NEW [--product brevo]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from dataclasses import asdict

from agentcatalog.api.db import Mongo
from agentcatalog.catalog.classify import classify
from agentcatalog.catalog.repository import CatalogRepository, NotFound
from agentcatalog.catalog.store import CatalogStore, catalog_root, product_dirs
from agentcatalog.catalog.sync import export_catalog, import_catalog
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.service import known_private_actions
from agentcatalog.settings import get_settings
from agentcatalog.verify.openapi_diff import fetch_official, render_markdown, verify


class CliError(Exception):
    pass


def _print_event(stage: str, message: str, **_: object) -> None:
    print(f"[{stage}] {message}", flush=True)


def _store(product: str | None) -> CatalogStore:
    """The product's folder. Without --product, use the only product there is."""
    if product:
        return CatalogStore.for_product(product)
    dirs = product_dirs()
    if len(dirs) != 1:
        names = ", ".join(d.name for d in dirs) or "none"
        raise CliError(f"pass --product (catalogs in {catalog_root()}: {names})")
    return CatalogStore(dirs[0])


def cmd_discover(args: argparse.Namespace) -> int:
    meta, public = discover_public(args.url, spec_urls=args.spec, emit=_print_event)
    if not public:
        raise CliError("no public actions found; try --spec <OpenAPI URL>")
    store = CatalogStore.for_product(meta.product)
    if args.files_only:
        # keep private actions found earlier (captures are not re-run by this command)
        private = [a for a in store.load_all() if a.visibility == "private"] if store.exists() else []
        actions = classify(public, private)
        store.save(meta, actions)
        print(f"saved {len(actions)} actions to {store.dir} (files only)")
        return 0

    async def work(repo: CatalogRepository) -> int:
        actions = classify(public, await known_private_actions(repo, meta.slug))
        version, created = await repo.save(meta, actions, source="discover")
        state = "new version" if created else "no changes, kept version"
        print(f"{version.product}: {state} {version.version} ({version.counts.get('total', 0)} actions) in MongoDB")
        await export_catalog(repo, version.product, store)
        print(f"exported to {store.dir}")
        return 0

    return asyncio.run(_with_repo(work))


def cmd_verify(args: argparse.Namespace) -> int:
    store = _store(args.product)
    if not store.exists():
        raise CliError(f"no catalog in {store.dir}: run `agentcatalog discover <url>` first")
    urls = args.spec or store.meta().spec_sources
    official = fetch_official(urls)
    report = verify(store.load_all(), official)
    report_dir = store.dir / "verification"
    report_dir.mkdir(parents=True, exist_ok=True)
    sources = [u for u, _ in official]
    (report_dir / "public-vs-openapi.md").write_text(render_markdown(report, sources))
    summary = {
        "ok": report.ok,
        "official_ops": report.official_ops,
        "matched_ops": report.matched_ops,
        "checked": report.checked,
        "missing": report.missing,
        "extra": report.extra,
        "mismatches": [asdict(m) for m in report.mismatches],
        "sources": sources,
    }
    (report_dir / "public-vs-openapi.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        f"official={report.official_ops} matched={report.matched_ops} missing={len(report.missing)} "
        f"extra={len(report.extra)} mismatches={len(report.mismatches)} -> {'PASS' if report.ok else 'FAIL'}"
    )
    for m in report.mismatches[:15]:
        print(f"  {m.action} {m.where}: {m.detail}")
    return 0 if report.ok else 1


async def _with_repo(work: Callable[[CatalogRepository], Awaitable[int]]) -> int:
    mongo = Mongo(get_settings())
    try:
        if not await mongo.ping():
            raise CliError(f"MongoDB is not reachable at {get_settings().mongodb_url}")
        repo = CatalogRepository(mongo.db)
        await repo.ensure_indexes()
        return await work(repo)
    finally:
        await mongo.close()


def cmd_import(args: argparse.Namespace) -> int:
    store = _store(args.product)

    async def work(repo: CatalogRepository) -> int:
        version, created = await import_catalog(repo, store)
        state = "new version" if created else "no changes, kept version"
        print(f"{version.product}: {state} {version.version} ({version.counts.get('total', 0)} actions)")
        return 0

    return asyncio.run(_with_repo(work))


def cmd_export(args: argparse.Namespace) -> int:
    store = _store(args.product)
    product = store.dir.name

    async def work(repo: CatalogRepository) -> int:
        version = await export_catalog(repo, product, store, args.version)
        print(f"{product}: exported version {version.version} to {store.dir}")
        return 0

    return asyncio.run(_with_repo(work))


def cmd_versions(args: argparse.Namespace) -> int:
    product = _store(args.product).dir.name

    async def work(repo: CatalogRepository) -> int:
        for v in await repo.list_versions(product):
            counts = ", ".join(f"{k}={n}" for k, n in sorted(v.counts.items()))
            print(f"v{v.version}  {v.created_at}  {v.source:<8}  {counts}  {v.content_hash[:12]}")
        return 0

    return asyncio.run(_with_repo(work))


def cmd_diff(args: argparse.Namespace) -> int:
    product = _store(args.product).dir.name

    async def work(repo: CatalogRepository) -> int:
        diff = await repo.diff(product, args.old, args.new)
        for label, ids in (("added", diff.added), ("removed", diff.removed), ("changed", diff.changed)):
            print(f"{label} ({len(ids)}): {', '.join(ids[:20])}{' ...' if len(ids) > 20 else ''}")
        return 0

    return asyncio.run(_with_repo(work))


def main() -> None:
    parser = argparse.ArgumentParser(prog="agentcatalog")
    sub = parser.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("discover", help="discover public actions, save them in MongoDB and export the files")
    d.add_argument("url", help="product URL, e.g. https://www.brevo.com")
    d.add_argument("--spec", action="append", help="OpenAPI URL to read instead of searching (repeatable)")
    d.add_argument("--files-only", action="store_true", help="write JSON files only, no MongoDB")
    d.set_defaults(func=cmd_discover)

    v = sub.add_parser("verify", help="compare the catalog with official OpenAPI spec(s)")
    v.add_argument("--product")
    v.add_argument("--spec", action="append", help="official spec URL (repeatable); defaults to discovered sources")
    v.set_defaults(func=cmd_verify)

    i = sub.add_parser("import", help="load the JSON catalog into MongoDB as a new version")
    i.add_argument("--product")
    i.set_defaults(func=cmd_import)

    e = sub.add_parser("export", help="write a catalog version from MongoDB to JSON files")
    e.add_argument("--product")
    e.add_argument("--version", type=int, help="default: latest")
    e.set_defaults(func=cmd_export)

    vs = sub.add_parser("versions", help="list catalog versions in MongoDB")
    vs.add_argument("--product")
    vs.set_defaults(func=cmd_versions)

    df = sub.add_parser("diff", help="actions added, removed or changed between two versions")
    df.add_argument("old", type=int)
    df.add_argument("new", type=int)
    df.add_argument("--product")
    df.set_defaults(func=cmd_diff)

    args = parser.parse_args()
    try:
        sys.exit(args.func(args))
    except (CliError, NotFound, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
