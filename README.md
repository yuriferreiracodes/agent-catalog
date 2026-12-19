# agent-catalog

An AI-powered system that discovers public APIs and private product actions, validates them, and builds a catalog that AI agents can use to execute actions.

Built for any SaaS product; [Brevo](https://www.brevo.com) is the target system used to develop and test it.

> Status: work in progress. Public discovery and its verification work; private action capture/replay, the web UI and the chat agent are next.

## How it works (so far)

1. **Public discovery** (`agentcatalog discover <product-url>`): finds the product's developer docs (common subdomains, homepage links, `llms.txt`), follows links to OpenAPI/Swagger documents (including HTML pages that index several specs) and turns every operation into a catalog action with its full parameters, request schema and response schemas. Nothing in the code is Brevo-specific.
2. **Verification** (`agentcatalog verify`): downloads the official spec again and compares it with the catalog on disk, action by action and schema by schema. `$ref`s on the official side are followed lazily by a different code path than the extractor's, so an extraction bug shows up as a mismatch instead of being copied to both sides. Tests break the catalog on purpose (13 kinds of errors) to prove the check fails when it should.
3. **Duplicates and coverage**: the same check finds duplicate actions (same id, or same method + path template) and writes a coverage report per API area (tag). CI runs it live against the official spec on every PR and every Monday.

Current result for Brevo: 324/324 documented operations, 100% exact, 0 mismatches, 0 duplicates ([report](catalog/brevo/verification/report.md)).

## Connect your account

The app shows how a product lets users sign in, then connects your own account. Open the UI and use **Connect your account**.

- **Login methods**: API methods come from the spec's `securitySchemes` (with a link to the docs page about authentication, from `llms.txt`). The browser login page is found from the "Log in" / "Sign in" link on the product's homepage.
- **API key**: paste it, or use `<PRODUCT>_API_KEY` from the server's `.env` (for example `BREVO_API_KEY`). The app tests it with one read-only call from the catalog (it prefers "who am I" endpoints such as `GET /account`) and saves it only if the call works.
- **Browser session**: sign in to the web app yourself, then in DevTools > Network copy one Fetch/XHR GET request as cURL and paste it. The app keeps only the cookies and auth headers. It accepts the session only if the request returns data with them **and fails without them**: an HTML page or a request that works logged out proves nothing. Sessions expire after 1, 8 or 24 hours. No clicks in the product are automated.
- **Secrets**: stored encrypted (Fernet) in `DATA_DIR` (`./.data`, git-ignored; a Docker volume in Compose), never in MongoDB, the catalog, evidence, logs or API answers. MongoDB keeps only the method, a masked hint (`xkey…a1b2`), cookie names, expiry and the last test result. Every loaded secret is replaced with `***` in all logs. **Disconnect** deletes them.


## Catalog format

One folder per product, so the same tool can hold catalogs of several products:

- `catalog/<product>/catalog.json`: metadata (auth methods, spec sources, version, content hash) + one summary line per action. This is what an agent searches.
- `catalog/<product>/actions/<id>.json`: one full action (method, path, parameters, request body schema, response schemas per status, visibility `public` / `private` / `both`, sources, replay status). An agent loads only the action it is about to execute.
- `catalog/<product>/verification/report.md` (and `.json`): the report of `agentcatalog verify`: result, coverage by category, missing, extra, mismatches and duplicates.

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

Ports busy? Set other host ports: `API_PORT=8100 UI_PORT=5273 docker compose up --build`.

### Without Docker

Requires [uv](https://docs.astral.sh/uv/), Node 22 and a MongoDB on `localhost:27017`.

```bash
cd backend
uv sync
uv run uvicorn agentcatalog.api.app:app --reload   # API on :8000
uv run agentcatalog discover https://www.brevo.com  # find specs, save a version in MongoDB, export files
uv run agentcatalog discover https://resend.com --spec https://resend.com/openapi.yaml  # give the spec URL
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

## API

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/api/discoveries` | Start a public discovery. Body: `{"product_url": "brevo.com", "spec_urls": []}`. `spec_urls` is optional: give an OpenAPI URL (or a page that lists specs) to skip the search. Returns the run (`202`). |
| `GET` | `/api/discoveries` | Recent runs. |
| `GET` | `/api/discoveries/{id}` | One run: status (`queued`, `running`, `succeeded`, `failed`), progress events and result (version, counts). |
| `GET` | `/api/catalogs` | Latest catalog version of each product. |
| `GET` | `/api/catalogs/{product}/versions` | All versions of a product. |
| `GET` | `/api/catalogs/{product}/actions?visibility=&q=&version=` | Search actions (filter by public/private/both, text search). |
| `GET` | `/api/catalogs/{product}/actions/{id}` | One full action with its schemas. |
| `POST` | `/api/catalogs/{product}/verifications?version=` | Compare a version with the official spec now; saves and returns the report. |
| `GET` | `/api/catalogs/{product}/verifications/latest` | Latest report (also made at the end of every discovery run). |
| `GET` | `/api/connections/options?product_url=` | Login methods for a product: API methods and the browser login page. |
| `GET` | `/api/connections/{product}` | Connection status (no secrets: masked hint, cookie names, expiry, last test). |
| `PUT` | `/api/connections/{product}/api-key` | `{method_id, api_key}` or `{method_id, use_env: true}`: test, then save encrypted. |
| `PUT` | `/api/connections/{product}/session` | `{curl, hours}`: a GET request copied from the signed-in app; test, then save encrypted. |
| `POST` | `/api/connections/{product}/test` | Test the saved credentials again. |
| `DELETE` | `/api/connections/{product}` | Disconnect: delete the saved secrets. |
| `GET` | `/api/health` | MongoDB and catalog status. |

Interactive docs: http://localhost:8000/docs

Discovery only calls public internet addresses. Every request, redirects included, is checked: `localhost`, private networks, Docker service names and cloud metadata addresses are blocked.

## Configuration

All config comes from environment variables; see `.env.example`.
No API keys, passwords or session data are stored in this repository.
