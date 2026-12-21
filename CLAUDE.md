# CLAUDE.md

Context and rules for AI coding agents working in this repo.

## What this project is

agent-catalog finds what a user can do in a SaaS product and turns those business
actions into a catalog an AI agent can use.

- **Public actions**: from the product's documented API (OpenAPI specs).
- **Private actions**: things a signed-in user can do in the web app that the public API does not offer. Found by recording the app's network calls.
- Each action is labeled `public`, `private` or `both`.
- A web app lets a user connect an account, run discovery, browse the catalog and run actions through a chat agent.

The system must work for **products it has never seen**. Brevo (brevo.com) is the
target product used to build and test it. Never add Brevo-only logic to discovery code:
product-specific facts belong in data (catalog, config), not in `if product == ...`.

## Architecture

```
backend/   Python 3.12, FastAPI, uv
  src/agentcatalog/
    api/          FastAPI app (app.py), MongoDB client (db.py), deps.py,
                  routes/ (discovery, private_discovery, catalog, connections, chat, replays)
    catalog/      model.py (Action), classify.py (public/private/both), invocation.py (inputs -> HTTP request),
                  store.py (JSON files), repository.py (MongoDB + versions), sync.py (import/export)
    discovery/    spec_finder.py (find specs from a URL), url_guard.py (public addresses only),
                  openapi_extract.py (spec -> actions), swagger2.py (2.0 read as 3.0), public.py,
                  runs.py (runs in MongoDB), service.py (run -> version),
                  auth_detect.py (login methods of a product),
                  private discovery: capture.py (HAR -> API calls), endpoints.py (group, templates, action),
                  schema_infer.py, describe.py (LLM or rules), redact.py, private.py, private_service.py,
                  recorder.py (Playwright auto-explore / record), evidence.py (captures in MongoDB -> files),
                  ai_explorer.py (LLM picks the next step on each screen), safety.py (policy + limits),
                  relink.py (check the public/private links again from saved captures)
    verify/       openapi_diff.py (compare with the official spec), swagger2.py (own reading of 2.0), duplicates.py,
                  report.py (JSON + Markdown), service.py (run + store verifications), evidence_scan.py (no secrets / personal data in evidence)
    connections/  secrets.py (encrypted vault, log redaction), probe.py (test a key or session, cURL parser),
                  browser_login.py (sign-in window: Chromium on TigerVNC, shown through noVNC),
                  service.py (connect, status in MongoDB without secrets, credentials for the executor)
    replay/       executor.py (action + inputs -> one HTTP call, safety checks, errors), checks.py (read the
                  result back in the product), service.py (replay records in MongoDB -> evidence files)
    agent/        tools.py (search_actions, use_actions, actions as LLM tools), chat.py (agent loop, approvals,
                  chats in MongoDB), grounding.py (every id of a write or a read must come from the chat; a write's item must match what the user named)
    settings.py   all config from env vars
    llm.py        LLM client: structured outputs and tool calling (OpenAI); `default_chat_llm()` (LLM_MODEL, chat)
                  and `default_llm()` (LLM_DISCOVERY_MODEL, private discovery)
    e2e.py        end-to-end check on a real account through the running app's API -> evidence/<product>/e2e/
    batch_replay.py  fresh agents re-run read actions and write scenarios (scenarios/<product>-writes.json) -> evidence/<product>/replay-batch/
    seed.py       first start with an empty database: load the committed catalogs and evidence (SEED_CATALOG)
    cli.py        `agentcatalog discover|verify|import|export|versions|diff|record|discover-private|run|e2e|replay-batch|relink`
  tests/
frontend/  React, TypeScript, Vite, lucide-react icons, Inter font (calls the backend on /api), tests/ (Node's test runner): App.tsx (sidebar, header,
           page by URL hash), pages Dashboard.tsx (Overview with the verification), Connect.tsx (Connections), Discovery,
           Catalog, Chat; ui.tsx (shared components), format.ts, index.css (design tokens). Show only real API data.
catalog/   the generated catalogs (committed), one folder per product: <product>/catalog.json, actions/, verification/
evidence/  redacted captures, replay records and the e2e report (committed); evidence/raw/ is git-ignored
docs/      ARCHITECTURE.md (components, data flow, decisions), screenshots
docker-compose.yml   mongo + backend + frontend; docker-compose.dev.yml mounts the code and reloads (dev only)
```

## Commands

```bash
docker compose up --build                 # full stack: UI on :5173, API on :8000
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build   # dev: reload on code change, no rebuild

cd backend
uv sync
uv run uvicorn agentcatalog.api.app:app --reload
uv run agentcatalog discover https://www.brevo.com
uv run agentcatalog verify                # must say PASS
uv run agentcatalog e2e --api http://localhost:8000   # real account, read-only unless --allow-writes
uv run agentcatalog replay-batch [--limit 10]         # fresh agents re-run read actions (costs LLM tokens)
uv run agentcatalog import | export | versions | diff OLD NEW
uv run ruff check . && uv run ruff format --check .
uv run pytest -q                          # all tests (CI)
uv run pytest -q -m "not slow"            # fast loop: skips the real-browser tests

cd frontend
npm ci && npm run dev
npm run lint && npm run typecheck && npm test && npm run build
```

## Rules

1. **No secrets in the repo.** No API keys, passwords, cookies, session tokens or personal data in code, catalog, evidence, tests, logs or commit messages. Config comes from env vars (`.env` is git-ignored; document new vars in `.env.example`). Use `SecretStr` for secrets in settings.
2. **The catalog must match the official spec.** Public schemas are copied from the spec, never invented or "improved". After any change to discovery or the catalog, run `agentcatalog verify`; it must PASS.
3. **The verifier must stay independent** from the extractor (own fetch, own `$ref` walking). If you change one, do not reuse the other's code to make tests pass. Every new check gets a test that breaks the catalog on purpose and expects a failure.
4. **Fetch only public addresses.** Any code that downloads a URL from a user or a page must use `guarded_client` (url_guard.py).
5. **Private actions run over HTTP only** (httpx + saved session). Never automate clicks in the product UI to execute an action. Playwright is only for login and for recording network calls. Exploration never types or submits forms, skips risky links and buttons (logout, delete, send, pay...) and holds back every write call, to any domain (recorded, not sent); WebSockets never connect while writes are held, and service workers are blocked. The LLM only proposes the next step; `SafetyPolicy` decides.
6. **Evidence is redacted** before it is written outside `evidence/raw/` (`redact.py`; `agentcatalog verify` scans it).
   A raw capture (HAR) holds cookies: read it in memory, never store it outside `evidence/raw/` or `*.har` (git-ignored). The LLM gets value-free outlines only.
   Secrets of connected accounts live only in the encrypted vault (`DATA_DIR`), never in MongoDB or API answers.
7. **Ask before actions with side effects** on a real account (send email, delete data) in the agent and in tests.
8. **Keep it simple.** No new dependency or abstraction without a clear need.

## Coding standards

- Python: type hints everywhere, Ruff (lint + format, line length 120), small functions, docstrings that explain *why*.
- Pydantic models for data that crosses a boundary (API, files, DB).
- Tests with pytest; network calls are mocked in unit tests. Repository tests use a real MongoDB on a throw-away database (skipped locally without MongoDB, required in CI).
- Catalog files are written sorted by action id, so a diff shows real changes only.
- TypeScript: strict mode, function components, no `any`.

## Git and PRs

- Branches: `feat/<name>`, one task from the project board per PR.
- Write titles, commits and PR text in **simple English (A1/A2)**.
- PR body sections: **Why**, **Changes**, **Acceptance Criteria** (with bold **Given:** / **When:** / **Then:**), **Testing** (real commands and results; say what was not run and why), **Impact**.
- Open PRs as draft first.
