# agent-catalog

An AI-powered system that discovers public APIs and private product actions, validates them, and builds a catalog that AI agents can use to execute actions.

Built for any SaaS product; [Brevo](https://www.brevo.com) is the target system used to develop and test it.

> Status: work in progress. Public discovery and its verification work; private action capture/replay, the web UI and the chat agent are next.

## How it works (so far)

1. **Public discovery** (`agentcatalog discover <product-url>`): finds the product's developer docs (common subdomains, homepage links, `llms.txt`), follows links to OpenAPI/Swagger documents (including HTML pages that index several specs) and turns every operation into a catalog action with its full parameters, request schema and response schemas. Nothing in the code is Brevo-specific.
2. **Verification** (`agentcatalog verify`): downloads the official spec again and compares it with the catalog on disk, action by action and schema by schema. `$ref`s on the official side are followed lazily by a different code path than the extractor's, so an extraction bug shows up as a mismatch instead of being copied to both sides. Tests break the catalog on purpose (13 kinds of errors) to prove the check fails when it should.

Current result for Brevo: 324/324 documented operations, 0 mismatches ([report](catalog/brevo/verification/public-vs-openapi.md)).

## Catalog format

One folder per product, so the same tool can hold catalogs of several products:

- `catalog/<product>/catalog.json`: metadata (auth methods, spec sources, version, content hash) + one summary line per action. This is what an agent searches.
- `catalog/<product>/actions/<id>.json`: one full action (method, path, parameters, request body schema, response schemas per status, visibility `public` / `private` / `both`, sources, replay status). An agent loads only the action it is about to execute.
- `catalog/<product>/verification/`: the report of `agentcatalog verify`.

### Public, private or both

- **public**: in the documented API only.
- **private**: seen only in the signed-in web app (captured network calls).
- **both**: the web app calls an endpoint that is also documented. Matching uses the HTTP method and the path template (parameter names and an extra path prefix are ignored). The public schemas stay as documented; the capture is kept as a second source.

### How an action is called

An agent sends one input object, grouped by where each value goes: `{"path": {...}, "query": {...}, "header": {...}, "body": ...}`. The inputs are checked against the action's JSON Schema before any request is sent. Path values are URL-encoded. Credentials are never stored in the catalog: they are added at the end (API key header, bearer token or browser session). Actions that write or delete data need the user's confirmation.

### Storage and versions

The app keeps catalogs in MongoDB. Every save that changes the actions makes a new version; old versions are kept. Saving the same content again does not make a new version. The JSON files are the export of a version (their `catalog.json` says which one).

## Project layout

```
backend/    Python 3.12 + FastAPI + uv (discovery, verification, API)
frontend/   React + TypeScript + Vite
catalog/    the generated catalog (JSON) and the verification report
evidence/   redacted captures and replay results
```

## Run it

### With Docker (recommended)

```bash
cp .env.example .env        # fill in your keys; .env is git-ignored
docker compose up --build
```

- UI: http://localhost:5173
- API health: http://localhost:8000/api/health (MongoDB + catalog status)

### Without Docker

Requires [uv](https://docs.astral.sh/uv/), Node 22 and a MongoDB on `localhost:27017`.

```bash
cd backend
uv sync
uv run uvicorn agentcatalog.api.app:app --reload   # API on :8000
uv run agentcatalog discover https://www.brevo.com  # rebuild the public catalog
uv run agentcatalog verify                          # compare with the official spec
uv run agentcatalog import                          # JSON files -> MongoDB (new version if changed)
uv run agentcatalog versions                        # list versions
uv run agentcatalog diff 1 2                        # actions added/removed/changed
uv run agentcatalog export [--version N]            # MongoDB -> JSON files
uv run pytest -q                                    # MongoDB tests are skipped if no MongoDB is running

cd ../frontend
npm ci
npm run dev                                         # UI on :5173
```

## Configuration

All config comes from environment variables; see `.env.example`.
No API keys, passwords or session data are stored in this repository.
