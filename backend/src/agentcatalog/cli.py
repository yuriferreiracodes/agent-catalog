"""Command line entry points.

uv run agentcatalog discover https://www.brevo.com
uv run agentcatalog verify --spec https://developers.brevo.com/openapi.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from agentcatalog.catalog.store import CatalogStore
from agentcatalog.discovery.public import discover_public
from agentcatalog.verify.openapi_diff import fetch_official, render_markdown, verify


def _print_event(stage: str, message: str, **_: object) -> None:
    print(f"[{stage}] {message}", flush=True)


def cmd_discover(args: argparse.Namespace) -> int:
    meta, actions = discover_public(args.url, emit=_print_event)
    if not actions:
        print("no public actions found", file=sys.stderr)
        return 1
    store = CatalogStore()
    # keep private actions already in the catalog
    if store.exists():
        actions += [a for a in store.load_all() if a.visibility == "private"]
    store.save(meta, actions)
    print(f"saved {len(actions)} actions to {store.dir}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    store = CatalogStore()
    if not store.exists():
        print(f"no catalog in {store.dir}: run `agentcatalog discover <url>` first", file=sys.stderr)
        return 1
    urls = args.spec or store.meta().spec_sources
    official = fetch_official(urls)
    report = verify(store.load_all(), official)
    report_dir = store.dir / "verification"
    report_dir.mkdir(parents=True, exist_ok=True)
    sources = [u for u, _ in official]
    (report_dir / "public-vs-openapi.md").write_text(render_markdown(report, sources))
    (report_dir / "public-vs-openapi.json").write_text(
        json.dumps(
            {
                "ok": report.ok,
                "official_ops": report.official_ops,
                "matched_ops": report.matched_ops,
                "checked": report.checked,
                "missing": report.missing,
                "extra": report.extra,
                "mismatches": [asdict(m) for m in report.mismatches],
                "sources": sources,
            },
            indent=2,
        )
        + "\n"
    )
    print(
        f"official={report.official_ops} matched={report.matched_ops} missing={len(report.missing)} "
        f"extra={len(report.extra)} mismatches={len(report.mismatches)} -> {'PASS' if report.ok else 'FAIL'}"
    )
    for m in report.mismatches[:15]:
        print(f"  {m.action} {m.where}: {m.detail}")
    return 0 if report.ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(prog="agentcatalog")
    sub = parser.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("discover", help="discover public actions from a product URL")
    d.add_argument("url")
    d.set_defaults(func=cmd_discover)
    v = sub.add_parser("verify", help="compare the catalog with official OpenAPI spec(s)")
    v.add_argument("--spec", action="append", help="official spec URL (repeatable); defaults to discovered sources")
    v.set_defaults(func=cmd_verify)
    args = parser.parse_args()
    sys.exit(args.func(args))
