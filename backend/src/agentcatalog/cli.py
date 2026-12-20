"""Command line entry points.

uv run agentcatalog discover https://www.brevo.com [--spec URL] [--files-only]
uv run agentcatalog verify [--product brevo] [--spec URL]
uv run agentcatalog import [--product brevo]          # JSON files -> MongoDB (new version if changed)
uv run agentcatalog export [--product brevo] [--version N]
uv run agentcatalog versions [--product brevo]
uv run agentcatalog diff OLD NEW [--product brevo]
uv run agentcatalog record https://app.brevo.com --url https://www.brevo.com [--explore 30 | --ai-steps 40] [--cdp URL]
uv run agentcatalog discover-private FILE.har --url https://www.brevo.com
uv run agentcatalog e2e [--api http://localhost:8000] [--allow-writes] [--cleanup]
uv run agentcatalog replay-batch [--visibility private] [--limit 10] [--batch-size 10] [--writes FILE [--tag T]]
uv run agentcatalog run ACTION_ID [--product brevo] [--inputs JSON] [--route public|private] [--yes] [--check JSON]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path

from agentcatalog.api.db import Mongo
from agentcatalog.catalog.classify import classify
from agentcatalog.catalog.repository import CatalogRepository, NotFound
from agentcatalog.catalog.store import CatalogStore, catalog_root, product_dirs
from agentcatalog.catalog.sync import export_catalog, import_catalog
from agentcatalog.discovery.capture import load_har
from agentcatalog.discovery.evidence import CaptureRepository, capture_ids, write_evidence
from agentcatalog.discovery.private_service import with_session_auth
from agentcatalog.discovery.public import discover_public
from agentcatalog.discovery.redact import redact_again
from agentcatalog.discovery.service import known_private_actions
from agentcatalog.replay.service import ReplayRepository, write_replays
from agentcatalog.settings import get_settings
from agentcatalog.verify.evidence_scan import scan_evidence
from agentcatalog.verify.report import render_markdown
from agentcatalog.verify.service import verify_actions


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
        store.save(with_session_auth(meta, actions), actions)
        print(f"saved {len(actions)} actions to {store.dir} (files only)")
        return 0

    async def work(repo: CatalogRepository) -> int:
        actions = classify(public, await known_private_actions(repo, meta.slug))
        version, created = await repo.save(with_session_auth(meta, actions), actions, source="discover")
        state = "new version" if created else "no changes, kept version"
        print(f"{version.product}: {state} {version.version} ({version.counts.get('total', 0)} actions) in MongoDB")
        await _export(repo, version.product, store)
        return 0

    return asyncio.run(_with_repo(work))


async def _export(repo: CatalogRepository, product: str, store: CatalogStore, version: int | None = None) -> None:
    """Catalog files + the redacted captures its private actions point to."""
    found = await export_catalog(repo, product, store, version)
    _, actions = await repo.load_all(product, found.version)
    ids = capture_ids(actions)
    captures = await CaptureRepository(repo.versions.database).get(product, ids)
    captures = {k: redact_again(v) for k, v in captures.items()}
    missing = sorted(set(ids) - set(captures))
    count = write_evidence(get_settings().evidence_dir / product / "captures", captures)
    replays = await ReplayRepository(repo.versions.database).list(product, limit=10_000)
    written = write_replays(get_settings().evidence_dir / product / "replays", replays)
    batches = get_settings().evidence_dir / product / "replay-batch"
    if batches.is_dir():  # the summary is built from the catalog, so it never disagrees with it
        from agentcatalog.batch_replay import write_summary

        write_summary(batches, actions)
    print(f"{product}: exported version {found.version} to {store.dir}, {count} captures and {written} replays")
    if missing:
        print(f"  warning: no capture stored for {', '.join(missing[:10])}")


def _save_entries(url: str, entries: list[dict], origin: str, replace: bool = False) -> int:
    """Captured calls -> private actions in MongoDB -> files (catalog + evidence)."""
    from agentcatalog.discovery.private_service import save_private

    async def work(repo: CatalogRepository) -> int:
        captures = CaptureRepository(repo.versions.database)
        await captures.ensure_indexes()
        version, created, found = await save_private(
            repo, captures, url, entries, origin, emit=_print_event, replace=replace
        )
        state = "new version" if created else "no changes, kept version"
        print(f"{version.product}: {state} {version.version} ({version.counts})")
        for action in found.actions:
            same = f" (same as public {action.replay_hints['same_as']})" if action.replay_hints.get("same_as") else ""
            print(f"  {action.method:6} {action.id}{same}")
        await _export(repo, version.product, CatalogStore.for_product(version.product))
        return 0

    return asyncio.run(_with_repo(work))


def cmd_discover_private(args: argparse.Namespace) -> int:
    entries = load_har(Path(args.har).read_bytes())
    return _save_entries(args.url, entries, "har", args.replace)


def cmd_record(args: argparse.Namespace) -> int:
    from agentcatalog.discovery.recorder import record_interactive

    ai_explore = None
    if args.ai_steps:
        from agentcatalog.discovery.ai_explorer import explore_with_ai, llm_decider
        from agentcatalog.discovery.safety import Limits
        from agentcatalog.llm import default_llm

        llm = default_llm()
        if llm is None:
            raise CliError("--ai-steps needs an LLM: set OPENAI_API_KEY in .env")
        limits = Limits(max_steps=args.ai_steps)

        def ai_explore(context, recorder, start_url):
            return explore_with_ai(context, recorder, start_url, llm_decider(llm), limits, _print_event)

    entries = record_interactive(
        args.app_url,
        get_settings().data_dir / "browser-profile",  # git-ignored; keeps the user signed in
        explore_pages=args.explore,
        cdp_url=args.cdp,
        ai_explore=ai_explore,
        emit=_print_event,
    )
    print(f"recorded {len(entries)} calls")
    if args.save_har:
        # raw: holds cookies. Only to a git-ignored place.
        out = Path(args.save_har)
        if out.suffix != ".har":
            raise CliError("--save-har must end with .har (git-ignored)")
        out.write_text(json.dumps({"log": {"version": "1.2", "entries": entries}}))
        print(f"raw HAR saved to {out} (git-ignored, holds your cookies: delete it when done)")
    return _save_entries(args.url, entries, "record", args.replace)


def cmd_verify(args: argparse.Namespace) -> int:
    store = _store(args.product)
    if not store.exists():
        raise CliError(f"no catalog in {store.dir}: run `agentcatalog discover <url>` first")
    actions = store.load_all()
    data = verify_actions(actions, args.spec or store.meta().spec_sources)
    report_dir = store.dir / "verification"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "report.md").write_text(render_markdown(data))
    (report_dir / "report.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    s = data["summary"]
    print(
        f"official={s['official_operations']} matched={s['matched']} exact={s['exact']} missing={s['missing']} "
        f"extra={s['extra']} mismatches={s['mismatches']} duplicates={s['duplicate_errors']} "
        f"coverage={s['coverage_percent']}% -> {'PASS' if data['ok'] else 'FAIL'}"
    )
    for m in data["mismatches"][:15]:
        print(f"  {m['action']} {m['where']}: {m['detail']}")
    for d in data["duplicates"][:15]:
        print(f"  {'duplicate' if d['error'] else 'warning'} {d['kind']} {d['key']}: {', '.join(d['action_ids'])}")
    evidence = get_settings().evidence_dir / store.dir.name
    leaks = scan_evidence(evidence)
    private = sum(1 for a in actions if a.visibility != "public")
    captures = len(list((evidence / "captures").glob("*.json")))
    replays = len(list((evidence / "replays").glob("*.json")))
    print(
        f"evidence: {captures} captures for {private} private/both actions, {replays} replays, "
        f"{len(leaks)} problems -> {'PASS' if not leaks else 'FAIL'}"
    )
    for leak in leaks[:15]:
        print(f"  {leak}")
    return 0 if data["ok"] and not leaks else 1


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
        await _export(repo, product, store, args.version)
        return 0

    return asyncio.run(_with_repo(work))


def cmd_relink(args: argparse.Namespace) -> int:
    """Check the `both` links of the latest version again (same effect, a shared answer field, one endpoint per
    action), from the captures already saved. No network, no LLM. Saves a new version and exports it."""
    from agentcatalog.discovery.relink import relink

    product = _store(args.product).dir.name

    async def work(repo: CatalogRepository) -> int:
        found, actions = await repo.load_all(product)
        captures = await CaptureRepository(repo.versions.database).get(product, capture_ids(actions))
        before = {a.id: a.replay_hints.get("private_endpoint") for a in actions if a.visibility == "both"}
        result = relink(actions, captures)
        after = {a.id: a.replay_hints.get("private_endpoint") for a in result.actions if a.visibility == "both"}
        for action_id in sorted(set(before) | set(after)):
            if before.get(action_id) != after.get(action_id):
                old, new = before.get(action_id), after.get(action_id)
                print(f"  {action_id}: {old and old['path']} -> {new and new['path'] or 'public only'}")
        for change in result.effects:
            print(f"  effect {change}")
        print(f"  rebuilt from captures: {', '.join(result.rebuilt) or 'none'}")
        version, created = await repo.save(found.meta, result.actions, source="relink")
        state = "new version" if created else "no changes, kept version"
        print(f"{product}: {state} {version.version} ({version.counts})")
        await _export(repo, product, _store(product))
        return 0

    return asyncio.run(_with_repo(work))


def cmd_run(args: argparse.Namespace) -> int:
    """Run one action with the connected account (the vault in DATA_DIR), like a fresh agent would."""
    from agentcatalog.connections.secrets import SecretVault
    from agentcatalog.connections.service import credentials_for, default_client
    from agentcatalog.replay.checks import Check
    from agentcatalog.replay.service import ReplayService, RunRequest

    product = _store(args.product).dir.name
    try:
        request = RunRequest(
            inputs=json.loads(args.inputs),
            route=args.route,
            confirm=args.yes,
            check=Check.model_validate_json(args.check) if args.check else None,
            by_fresh_agent=args.fresh_agent,
        )
    except ValueError as exc:
        raise CliError(f"bad --inputs or --check: {exc}") from None
    settings = get_settings()
    vault = SecretVault(settings.data_dir, settings.secret_key.get_secret_value() if settings.secret_key else None)

    async def work(repo: CatalogRepository) -> int:
        replays = ReplayRepository(repo.versions.database)
        await replays.ensure_indexes()
        service = ReplayService(repo, replays, lambda p: credentials_for(vault, p), default_client)
        record = await service.run(product, args.action_id, request)
        print(f"{record.action_id} via {record.route}: {record.outcome} ({record.message}) -> {record.status}")
        if record.endpoint:
            print(f"  {record.endpoint}  {record.duration_ms} ms")
        for problem in record.schema_problems:
            print(f"  response schema: {problem}")
        if record.verification:
            v = record.verification
            print(f"  check: {'PASS' if v.passed else 'FAIL'} {v.message}")
            for problem in v.problems:
                print(f"    {problem}")
        if record.sent:
            print(f"  evidence: {record.evidence_path} (written by `agentcatalog export`)")
        if args.show:
            print(json.dumps(record.samples[0]["response"] if record.samples else None, indent=2)[:4000])
        return 0 if record.status in ("passed", "unverified") else 1

    return asyncio.run(_with_repo(work))


def cmd_e2e(args: argparse.Namespace) -> int:
    """The full flow on a real account through the running app, then the evidence export."""
    from agentcatalog.e2e import run_e2e, write_report

    product = _store(args.product).dir.name
    try:
        report = run_e2e(args.api, product, args.allow_writes, args.cleanup)
    except (RuntimeError, OSError) as exc:
        raise CliError(f"end-to-end check stopped: {exc}") from None
    write_report(get_settings().evidence_dir / product / "e2e", report)

    async def work(repo: CatalogRepository) -> int:
        await _export(repo, product, _store(product))
        return 0

    asyncio.run(_with_repo(work))
    print(f"report: evidence/{product}/e2e/report.md -> {'PASS' if report.ok else 'FAIL'}")
    return 0 if report.ok else 1


def cmd_replay_batch(args: argparse.Namespace) -> int:
    """Fresh agents re-run actions on a real account through the running app, then the evidence export."""
    from agentcatalog.batch_replay import run_batches, run_scenarios, write_report

    product = _store(args.product).dir.name
    ids = [i.strip() for i in args.ids.split(",") if i.strip()] if args.ids else None
    try:
        if args.writes:
            report = run_scenarios(args.api, product, Path(args.writes), tag=args.tag or "")
        else:
            report = run_batches(args.api, product, args.visibility, args.offset, args.limit, args.batch_size, ids=ids)
    except (RuntimeError, OSError) as exc:
        raise CliError(f"batch replay stopped: {exc}") from None
    directory = get_settings().evidence_dir / product / "replay-batch"
    path = write_report(directory, report)

    async def work(repo: CatalogRepository) -> int:
        await _export(repo, product, _store(product))
        return 0

    asyncio.run(_with_repo(work))  # the export also writes the summary, from the catalog's new statuses
    print(f"report: {path} -> {report.counts()}, tokens {dict(report.usage)}")
    return 0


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

    r = sub.add_parser("record", help="open a browser, sign in, click around: find private actions")
    r.add_argument("app_url", help="the signed-in app, e.g. https://app.brevo.com")
    r.add_argument("--url", required=True, help="product URL, e.g. https://www.brevo.com")
    r.add_argument("--explore", type=int, default=0, metavar="PAGES", help="auto-explore N pages after sign in")
    r.add_argument("--ai-steps", type=int, default=0, metavar="N", help="after sign in, let the LLM explore N steps")
    r.add_argument("--cdp", help="use your own Chrome (started with --remote-debugging-port=9222)")
    r.add_argument("--save-har", help="also save the raw capture (*.har, git-ignored)")
    r.add_argument("--replace", action="store_true", help="start fresh: drop private actions found before")
    r.set_defaults(func=cmd_record)

    rn = sub.add_parser("run", help="run one action over HTTP with the connected account, check it, keep evidence")
    rn.add_argument("action_id")
    rn.add_argument("--product")
    rn.add_argument("--inputs", default="{}", help='JSON: {"path": {...}, "query": {...}, "body": ...}')
    rn.add_argument("--route", choices=["public", "private"], help="for `both` actions: API key or web app session")
    rn.add_argument("--yes", action="store_true", help="confirm an action that changes data")
    rn.add_argument("--check", help='JSON: {"action_id": ..., "inputs": {...}, "status": 404, "contains": [...]}')
    rn.add_argument("--fresh-agent", action="store_true", help="mark the replay as done by a fresh agent")
    rn.add_argument("--show", action="store_true", help="print the redacted answer")
    rn.set_defaults(func=cmd_run)

    ee = sub.add_parser("e2e", help="end-to-end check on a real account through the running app, then export")
    ee.add_argument("--product")
    ee.add_argument("--api", default="http://localhost:8000", help="the running app (Docker: http://localhost:8000)")
    ee.add_argument("--allow-writes", action="store_true", help="run the Eduardo request: creates a contact and a list")
    ee.add_argument("--cleanup", action="store_true", help="delete the test contact and list afterwards")
    ee.set_defaults(func=cmd_e2e)

    rb = sub.add_parser("replay-batch", help="fresh agents re-run read actions on a real account, then export")
    rb.add_argument("--product")
    rb.add_argument("--api", default="http://localhost:8000", help="the running app (Docker: http://localhost:8000)")
    rb.add_argument("--visibility", choices=["public", "private", "both"], help="only this visibility")
    rb.add_argument("--offset", type=int, default=0, help="skip the first N read actions (sorted by id)")
    rb.add_argument("--limit", type=int, help="run at most N read actions (start small to measure the cost)")
    rb.add_argument("--batch-size", type=int, default=10, help="actions per fresh chat")
    rb.add_argument("--ids", help="only these action ids, comma separated (for example to run some again)")
    rb.add_argument(
        "--writes",
        help="run the write scenarios of this file instead (creates, changes and deletes test items; approves them)",
    )
    rb.add_argument("--tag", help="test name prefix for --writes ({base}); give the same one to a cleanup file")
    rb.set_defaults(func=cmd_replay_batch)

    rl = sub.add_parser("relink", help="check the public/private links again from the saved captures, then export")
    rl.add_argument("--product")
    rl.set_defaults(func=cmd_relink)

    dp = sub.add_parser("discover-private", help="find private actions in a HAR file from DevTools")
    dp.add_argument("har", help="HAR file (DevTools > Network > Save all as HAR)")
    dp.add_argument("--url", required=True, help="product URL, e.g. https://www.brevo.com")
    dp.add_argument("--replace", action="store_true", help="start fresh: drop private actions found before")
    dp.set_defaults(func=cmd_discover_private)

    args = parser.parse_args()
    try:
        sys.exit(args.func(args))
    except (CliError, NotFound, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
