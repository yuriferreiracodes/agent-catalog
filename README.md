# agent-catalog

An AI-powered system that discovers public APIs and private product actions, validates them, and builds a catalog that AI agents can use to execute actions.

Built for any SaaS product; [Brevo](https://www.brevo.com) is the target system used to develop and test it. Architecture, decisions and trade-offs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Results (Brevo)

| | |
| --- | --- |
| Catalog | **400 actions**: 304 `public` (documented API only), 20 `both` (documented, and the web app uses them too), 76 `private` (only in the signed-in web app) |
| Public API coverage | **324/324** official operations, 100% exact, 0 mismatches, 0 missing, 0 duplicates ([report](catalog/brevo/verification/report.md)), checked by an independent verifier and live in CI |
| Private actions | found by an AI-guided explorer in the real web app (reads) and from HARs of changes made on purpose (writes: UTM settings, contact bulk delete, contacts table views, Apple MPP setting), named and classified by an LLM, each with a redacted capture ([evidence/brevo/captures](evidence/brevo/captures)) |
| Execution | a **fresh agent** ran public and private actions over HTTP with my account; every private endpoint refused the same call **without** the session (HTTP 401/403) ([end-to-end report](evidence/brevo/e2e/report.md), [replays](evidence/brevo/replays)) |
| Fresh agent replay | **123 of 195 read actions** passed on a real account, each run by a new chat that knows only the catalog: **62/67 private**, 16/18 both, 45/110 public. The rest: 42 not run because the account has no such item (no workflow, loyalty program...: no real id to use) and 30 refused by the product (mostly the free plan, HTTP 403). **Writes**: create-change-delete scenarios and sample data, 29 write actions checked in the product, every test item deleted and read back as gone (404). **Private writes: 4** (`update_utm_settings`, `update_contacts_by_bulk_action`, `create_view`, `delete_view_order`), each run by a fresh agent from a plain request over the web app API with the session, and checked by a read: the sent value read back, the deleted contact 404, the new view in the list of views and then not ([summary](evidence/brevo/replay-batch/summary.md)) |
| Safety | writes need approval (agent, UI, API), exploration never sends a write, credentials only go to the product's domain, no secrets or personal data in the repository |

## Review it

1. `cp .env.example .env`, add `OPENAI_API_KEY` (for the explorer and the chat agent), then `docker compose up --build` and open http://localhost:5173. On the first start the backend loads the committed Brevo catalog (370 actions), the private captures, the replay records and the last verification, so every page has data at once. A discovery you run makes a new version; it never mixes with the loaded one.
2. **Overview**: catalog counts, public API coverage, the public / private / both split, and the private actions a fresh agent replayed (with evidence). **Verify now** downloads the official specs again.
3. **Connections**: enter `https://www.brevo.com`. The app finds the login page and shows how to connect a **browser session** (sign in at app.brevo.com, DevTools > Network, copy one Fetch/XHR GET as cURL, paste it). This works before any discovery: the product's domain comes from the URL.
4. **Discovery > Start discovery**: public discovery from `https://www.brevo.com` with live progress (about a minute). Back in **Connections**, the API login method from the spec now shows: add an API key from your own Brevo account (Settings > SMTP & API).
5. **Discovery > Private discovery > Explore with my session** (AI-guided): watch the explorer, see the private actions it finds. Writes are held back, so your data does not change.
6. **Action Catalog**: filter **Public / Private / Both**, open an action, **Run this action** (for example a private one such as `get_account_permissions`).
7. **Agent Chat > New chat**: *"Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list"*. The agent reads first, shows its plan (for example: create the Newsletter list, then create Eduardo in it), runs it after one **Approve**, and shows how each result was checked.
8. Or all at once: `cd backend && uv run agentcatalog e2e --api http://localhost:8000` (add `--allow-writes --cleanup` for the Eduardo request).

## End-to-end check

`agentcatalog e2e` uses the running app only through its HTTP API, like the UI, and then exports the catalog and the evidence:

1. the connected API key and session still work;
2. the public catalog still matches the official spec (the verifier, live);
3. a **fresh agent** (new chat, catalog only) answers a question with public actions;
4. a fresh agent answers with **private** actions (the web app's own API, with the session); each private endpoint is then called **without credentials** and must refuse, which shows the action really needs the signed-in session;
5. with `--allow-writes`: the acceptance request (Eduardo + Newsletter). Every write is approved (the flag is the owner's approval). The script then checks the result **in Brevo itself**, independently of the agent: the contact exists, and one of its lists, read by id, is named "Newsletter" (in *some* list is not enough). `--cleanup` deletes the test contact and the lists the run created.

Report: [evidence/brevo/e2e/report.md](evidence/brevo/e2e/report.md) (redacted; `agentcatalog verify` scans it).

## Batch replay

`agentcatalog replay-batch` checks how much of the catalog a fresh agent can really run. It gives the catalog's read actions, 10 at a time, each batch to a **new chat** (catalog only). The agent loads them, fills the inputs from the account (when an action needs an id, it reads a list first and takes a real one) and runs them. Writes are always declined, so no data changes.

```bash
cd backend
uv run agentcatalog replay-batch --limit 10          # a small run first: the report shows the LLM tokens (cost)
uv run agentcatalog replay-batch                     # all read actions (Brevo: 172, about 15 minutes)
uv run agentcatalog replay-batch --ids a,b           # some actions again, for example after a fix
uv run agentcatalog replay-batch --writes scenarios/brevo-writes.json   # create, change and delete test items
```

**Writes** come from a scenario file (data, one per product): each scenario is one plain request such as *"Create a contact folder named {tag}, rename it to {tag}-b, then delete it"*, given to a new chat. The script approves the plan (the flag is the owner's approval, like `e2e --allow-writes`); the app checks every write in the product, and a delete passes only when the item reads back as gone (404), so nothing is left in the account. No scenario sends email or SMS.

**Sample data** (for the reads that need a real id): a new free account has no deal, task, campaign or loyalty program, so the agent cannot run `deals_get_adeal` and others (it says so; it never invents an id). A scenario with `"keep": true` only creates; `{base}` is the run's `--tag`, the same in every scenario, so a cleanup file with the same tag finds the items by name:

```bash
uv run agentcatalog replay-batch --writes scenarios/brevo-sample-data.json --tag sample1219          # create test items (kept)
uv run agentcatalog replay-batch --visibility public                                                 # the reads again, now with real ids
uv run agentcatalog replay-batch --writes scenarios/brevo-sample-data-cleanup.json --tag sample1219  # delete them (each checked: 404)
```

Each run writes a report with one line per action (result, reason, evidence file) and the LLM tokens used, and `summary.md` keeps the latest result of each action over all runs: [evidence/brevo/replay-batch](evidence/brevo/replay-batch). When the agent did not run an action, its own reason is kept (for example "automation_list_workflows returned 0 workflows, so no real workflowId exists"): it never invents an id. The full Brevo run used about 3.2M input tokens (75% cached) and 56k output tokens with `gpt-5.4`.

## How it works

1. **Public discovery** (`agentcatalog discover <product-url>`): finds the product's developer docs (common subdomains, homepage links, `llms.txt`), follows links to OpenAPI/Swagger documents (including HTML pages that index several specs) and turns every operation into a catalog action with its full parameters, request schema and response schemas. Nothing in the code is Brevo-specific.
2. **Verification** (`agentcatalog verify`): downloads the official spec again and compares it with the catalog on disk, action by action and schema by schema. `$ref`s on the official side are followed lazily by a different code path than the extractor's, so an extraction bug shows up as a mismatch instead of being copied to both sides. Tests break the catalog on purpose (13 kinds of errors) to prove the check fails when it should.
3. **Duplicates and coverage**: the same check finds duplicate actions (same id, or same method + path template) and writes a coverage report per API area (tag). CI runs it live against the official spec on every PR and every Monday.
   **Which spec is the reference.** Brevo has two OpenAPI files. The current docs (`developers.brevo.com`) publish 15 specs, one per area, with **324 operations**: the docs' own `llms.txt` points to them (`openapi.json` is a page that lists the 15), and the API Reference has one page per operation (317 + 4 custom objects + 3 payments = 324). The catalog uses these, because they are what the docs show to a user today. The older single file, `https://api.brevo.com/v3/swagger_definition_v3.yml` (326 operations), is not the same: 11 operations are only there (for example `POST /transactionalSMS/sms`, `POST /contacts/batch`, creating and updating automation workflows, `DELETE`/`PATCH /crm/attributes/{id}`), and 9 are only in the current docs (the `/segments` API and two product alert deletes). Its schemas are also written another way (`allOf`, examples, other operation ids), so the verifier reports thousands of form differences against it. To check it yourself: `uv run agentcatalog verify --spec https://api.brevo.com/v3/swagger_definition_v3.yml` (it rewrites `catalog/brevo/verification/`; `git checkout catalog` after). With more time: read both, keep the union, and mark the operations that only one of them documents.
4. **Private discovery**: records the signed-in web app's own network calls and turns them into `private` actions (or marks public ones `both`), with a redacted capture for each one in `evidence/`.
5. **Executor and replay**: runs any action over HTTP with the connected account, checks the result in the product, saves the evidence.
6. **Chat agent**: a fresh agent that finds actions in the catalog, loads them as tools, runs reads, and asks before writes.

## Web UI

Everything can be done in the browser (http://localhost:5173 with Docker). A collapsible left sidebar holds the pages; the header shows the product and its connection status. The page is in the URL (`#/catalog`), so reload and back work. Every number on the screen comes from the API: nothing is estimated or made up.

| Page | What you can do |
| --- | --- |
| **Overview** | One page for the review criteria: catalog actions, **public API coverage** (324/324), private actions captured and **replayed by a fresh agent** (each with its evidence), the public / private / both split, and the last verification (PASS, differences by category). **Verify now** runs the independent verifier again. |
| **Connections** | The **product URL** and the **login methods found** (API key in the `api-key` header, OAuth2 found but not supported, browser session). **API key** and **browser session** in separate panels: status, expiry, last validation, and masked hints only (never keys, cookies or tokens). Test, replace or disconnect. |
| **Discovery** | Tabs for **public** (product URL; spec URL under Advanced settings) and **private** discovery (**AI-guided exploration** and **HAR import** in separate panels; the safety policy is shown). **Live progress** (Server-Sent Events) with the real stages, elapsed time, actions found and events. |
| **Action Catalog** | Full-width table with search, **Public / Private / Both**, category, effect and replay status filters, and pages. Click a row: a side drawer with the call on top; description, auth, sources, schemas, the last run with its evidence and **Run this action** (inputs prefilled, route for `both`, a checkbox to confirm writes) are in closed sections. |
| **Agent Chat** | **New chat** starts a fresh agent. Every search, loaded tool and action run is shown, with the route (**public API** or **web app session**), the result, the check and the redacted evidence. Before any change the agent shows its **plan** in plain words; one **Approve** runs it (a delete, or a write with an id warning, still asks on its own). A single write shows one plain line, ids as names, with the request under details. The top bar shows the model; the page says where its key lives (`OPENAI_API_KEY` in the server `.env`, never in the browser). |

| Overview | Action Catalog |
| --- | --- |
| ![Overview](docs/screenshots/overview.png) | ![Catalog](docs/screenshots/catalog.png) |
| **Discovery** | **Agent Chat** |
| ![Discovery](docs/screenshots/discovery.png) | ![Chat](docs/screenshots/chat.png) |

## Connect your account

The app shows how a product lets users sign in, then connects your own account. Open the UI and use **Connect your account**.

- **Login methods**: API methods come from the spec's `securitySchemes` (with a link to the docs page about authentication, from `llms.txt`). The browser login page is found from the "Log in" / "Sign in" link on the product's homepage.
- **API key**: paste it, or use `<PRODUCT>_API_KEY` from the server's `.env` (for example `BREVO_API_KEY`). The app tests it with one read-only call from the catalog (it prefers "who am I" endpoints such as `GET /account`) and saves it only if the call works.
- **Browser session**: sign in to the web app yourself, then in DevTools > Network copy one Fetch/XHR GET request as cURL and paste it. The app keeps only the cookies and auth headers. It accepts the session only if the request returns data with them **and fails without them**: an HTML page or a request that works logged out proves nothing. Sessions expire after 1, 8 or 24 hours. No clicks in the product are automated.
- **Secrets**: stored encrypted (Fernet) in `DATA_DIR` (`./.data`, git-ignored; a Docker volume in Compose), never in MongoDB, the catalog, evidence, logs or API answers. MongoDB keeps only the method, a masked hint (`xkey…a1b2`), cookie names, expiry and the last test result. Every loaded secret is replaced with `***` in all logs. **Disconnect** deletes them.


## Private discovery

Finds what a signed-in user can do in the web app that the public API does not offer. Three ways to capture the web app's network calls, one pipeline after:

1. **Explore with my session** (UI, or `POST /api/discoveries/private`): needs a connected browser session. A headless Chromium opens the app with the session cookies. Two modes:
   - **AI-guided** (`mode: "ai"`, default): an LLM looks at each screen (visible links, buttons, tabs, menus) and picks the next step with a structured output (`open` / `click` / `back` / `done` + element id), like a curious user. It also finds features that appear only after a click (tabs, "show more", "create" forms, opened but never submitted). Without an LLM key, a rule-based explorer does the same loop (new pages first, then tabs and buttons).
   - **Follow links** (`mode: "links"`): visits the app's own links, page after page. No LLM.

   Every request passes the public-address check, and every write call (POST/PUT/PATCH/DELETE), **to any domain** and of any kind (fetch, form post, beacon), is **not sent**: the product's own ones are recorded, so no data changes. WebSockets never connect while writes are held (a real-browser test showed `context.route` does not see them: the handshake reached the server), and service workers are blocked.
2. **Upload a HAR file** (UI, `POST /api/discoveries/private/har`, or `agentcatalog discover-private FILE.har --url URL`): use the app with DevTools open, then Network > Save all as HAR. Use this to capture writes on purpose (create a test contact...). The file is read in memory and never stored.
3. **Record in a visible browser** (`agentcatalog record https://app.brevo.com --url https://www.brevo.com --ai-steps 40`, or `--explore 30` for links): sign in, watch the LLM explore (or follow links), then click around yourself; press Enter to finish. `--cdp http://localhost:9222` uses your own Chrome instead (needed when you sign in with Google, which blocks automated browsers).

**Safety policy for AI-guided exploration** (`discovery/safety.py`, product-agnostic: it reads only what any page shows). The LLM proposes, the policy decides:

- never types, never touches form fields, never submits a form, never uploads;
- never clicks anything whose text or link looks destructive or costly (delete, remove, send, publish, schedule, save, import, export, pay, upgrade, invite, log out...), in English, Portuguese, Spanish, French, German and Italian; never follows links that leave the product, or go to a login page, a file, or billing / payment / upgrade areas;
- a navigation item is tried once in the whole run (it is the same on every page); an element whose click failed is not offered again;
- unsafe elements are removed from what the LLM sees, and the policy checks the answer again (unknown ids, repeats, `open` on a button are refused);
- limits: steps, pages, LLM calls, minutes, and it stops after 8 steps in a row without a new endpoint or page; it stops too after 3 bad LLM answers in a row;
- pop-ups are closed, dialogs dismissed, downloads refused; if a step leaves the app, the browser goes back to it;
- the LLM sees page paths, titles and element texts (emails and tokens hidden) and the API paths found so far. Never cookies, headers or captured data.

Progress is live: every step is an event (`step 12: click 'Segments' on /contact/list: +3 calls, 1 new endpoints`), streamed with Server-Sent Events (`GET /api/discoveries/{id}/events`).

The pipeline (nothing product-specific):

- **Filter**: keep the product's own API calls (its domain and subdomains, data in or out, success); drop pages, scripts, images, third parties, preflights and errors.
- **Group** into endpoints: method + host + path template. Path segments that look like ids (numbers, UUIDs, long hex or mixed tokens, emails) become parameters (`/contacts/123` -> `/contacts/{contactId}`).
- **Infer** query parameters, request and response JSON Schemas from the samples (shape only, never values).
- **Deduplicate**: calls are grouped by endpoint; a new run replaces old captures of the same endpoint and keeps the others; ids are unique.
- **Describe and classify** with an LLM when `OPENAI_API_KEY` is set: name, description, category, business action or noise (tracking, feature flags, UI), and whether it is the same as a documented public action. The LLM sees a value-free outline only; its `same_as` answer is accepted only if it is one of the candidate public actions with the same method. Without a key, simple rules from the path are used.
- **Classify**: public / private / both (by path match, or the LLM's `same_as`).
- **Evidence**: one redacted capture per action in `evidence/<product>/captures/<id>.json`: cookies dropped, auth/csrf headers `***`, values under sensitive keys `***` (and every value inside a sensitive object, like an `address`), emails / phones / tokens `***` (also inside longer texts and URL paths), the account owner's name, email and company hidden wherever they appear, long lists cut. `agentcatalog verify` scans the evidence with its own patterns and fails if anything looks like a secret or personal data.

A run makes a new catalog version in MongoDB (private actions from earlier runs are kept; **Start fresh** / `replace` drops them). `agentcatalog export` writes the catalog files and the captures to commit.

Known gaps: auto-explore only finds what pages load by themselves (reads); writes are found from held-back calls or a HAR/recording where you do them. Apps that keep the session token in browser storage instead of cookies cannot be auto-explored with a copied session (use the HAR or the recorder). Without an LLM key, names are rule-based and some noise stays.

## Run an action (executor and replay)

A catalog action runs over HTTP only (httpx), never by clicking in the product:

```bash
# in Docker the vault with your connection is in the backend container
docker compose exec backend agentcatalog run get_account_permissions --product brevo
docker compose exec backend agentcatalog run contacts_get_contacts --inputs '{"query": {"limit": 1}}' --show
docker compose exec backend agentcatalog run contacts_get_lists --route private   # a `both` action, the web app way
```

or `POST /api/catalogs/{product}/actions/{id}/run` with `{"inputs": {...}, "confirm": false}`.

1. **Safety first, nothing is sent until:**
   - a write or delete has `confirm: true` (`--yes`); otherwise the outcome is `needs_confirmation`;
   - the inputs match the action's JSON Schema (`invalid_input`, with the reason);
   - the action has a credential we hold (`no_credentials`);
   - the URL is on the product's own domain (`blocked`): a key or cookie never goes anywhere else.
2. **Run**: public actions use the API key; private actions use the saved session (cookies + CSRF/auth headers + the same User-Agent). A `both` action uses the API when the key is connected, otherwise the web app's own endpoint with the session (`route` chooses).
3. **Errors are explained**, so an agent can fix its inputs: `auth_failed` (401/403), `not_signed_in` (a redirect to login, or an HTML page instead of data), `http_error` with the product's own message (`HTTP 400: email is not valid`), `timeout`, `network_error`. Reads are retried once on 429/502/503/504 and timeouts (waiting `Retry-After`, max 5 s). **Writes are never sent twice.**
4. **Check the answer**: the response is compared with the action's response schema. Differences are reported, not fatal (real APIs do not always match their spec: Brevo's `/account` answers `credits: 300`, the spec says string).
5. **Check the real result in the product**: a 2xx only says the product accepted the request. After a write, another catalog action reads it back:
   - create `POST /things` -> `GET /things/{new id}` must show the values we sent;
   - update `PUT|PATCH /things/{id}` -> `GET /things/{id}` must show each sent value under its own key, booleans included (`{"utmTrackingEnabled": false}` must read back as `false`; a bare `false` would match almost any answer, so it was skipped before and such a check compared nothing);
   - delete `DELETE /things/{id}` -> `GET /things/{id}` must answer 404.

   The pair is found from the path shape, so it works for any product. When the catalog has no such read action, the caller can give its own check (`{"action_id", "inputs", "status", "contains"}`). A check may only run read actions, and it tries 3 times (some products show a change a moment later). A write with no possible check is `unverified`, not `passed`.
6. **Evidence**: every call that was sent becomes a replay record (MongoDB `replays`; `agentcatalog export` writes `evidence/<product>/replays/<time>.<id>.<action>.json`): action, route, endpoint, outcome, schema problems, the check and its result, `by_fresh_agent`, and the redacted request and answer of the action and of the check (same redaction as captures; `agentcatalog verify` scans them). The action in the catalog gets `replay: {status, evidence, verified_at, by_fresh_agent}`. Running an action does not make a new catalog version, and an unchanged action keeps its replay result in the next version.

Live runs (my account): `account_get_account` (public API), `contacts_get_lists` (`both`, through the web app endpoint `segments-api.brevo.com/segment/lists` with the session), `get_account_permissions` and `get_profile_information` (private), and a `404` read, all in `evidence/brevo/replays/`.

Known gaps: the private route of a `both` action sends path values only (the web app's own query and body fields are not known). Request bodies other than JSON and forms (file uploads) are not supported. The read-back check needs REST-like paths; otherwise the caller gives the check.

## Chat agent

In the UI, **Agent Chat > New chat**. A new chat knows only the catalog: no discovery context, no memory of other chats. Its replays are marked `by_fresh_agent: true`.

- **Catalog actions become tools while the chat goes on.** A catalog has hundreds of actions, too many tools for one LLM call. The agent starts with two tools: `search_actions(query)` (ranked by words in the name, id, category and description) and `use_actions(ids)`. Each action it loads becomes a real tool (OpenAI tool calling) whose parameters are the action's input JSON Schema (up to 12 at a time; very large body schemas are shortened, and the inputs are still validated when the action runs).
- **It runs several actions per request**: up to 12 LLM steps per message. A read the agent repeats with the same inputs is not sent again.
- **Reads run at once. Anything that changes data waits for the user**: the chat shows the action and its inputs with **Approve and run** / **Decline**. Only after approval does the executor run it (with `confirm`). A new message instead of an answer counts as "declined". The LLM cannot skip this: the check is in code, not in the prompt.
- Each action goes through the executor (HTTP only, checks, read-back check, replay evidence), and the agent reports the `check` result at the end. The chat links each run to its evidence.
- The LLM gets the real answers (cut to 6,000 characters, with known secrets removed), because it needs ids and names. Chats are stored in MongoDB (`chats`, local only, never exported).

Model: `LLM_MODEL` (default `gpt-5.4`). In my tests `gpt-4o-mini` looped (reading the same list again and again) and used the wrong list. `gpt-4.1-mini` worked, but it missed easy facts: asked "How many contacts do I have?", it saw `count: 1` in the answer and still said it could not tell the total. `gpt-5.4` answers "You have 1 contact" and explains that the number comes from `count`.

Example (live, my account): *"Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list"*: the agent searched (`create contact`, `add contact to list`), loaded `contacts_create_contact`, `contacts_get_lists` and `contacts_add_contact_to_list`, read the lists, and said that there is only "Sua primeira lista", then asked whether to create "Newsletter".

Assumption: the brief does not say whether the "Newsletter" list exists. A new free account does not have it, so the agent asks, and creates it after **Approve**. If the account has it, the agent uses it.

Every write is checked before it reaches **Approve** (`agent/grounding.py`): each id it sends must come from a result in the chat, and when the user names a kind of item ("the Newsletter **list**"), the id must point to the item with that name. Otherwise the call goes back to the model once. This is not product-specific (lists, folders, segments, templates...). It exists because a real run put Eduardo in "Sua primeira lista" and said "Newsletter".

The plan is checked the same way before the user sees it: each step names its catalog action, the items it needs and the item it creates. A step that needs an item no result showed and no earlier step creates (so "create Newsletter" must come before "add to Newsletter"), or that uses another item than the one the user named, sends the plan back to the model. An approved plan runs only its own actions and stops at the first failed step.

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

An agent sends one input object, grouped by where each value goes: `{"path": {...}, "query": {...}, "header": {...}, "body": ...}`. The inputs are checked against the action's JSON Schema before any request is sent. Path values are URL-encoded. Credentials are never stored in the catalog: they are added at the end (API key header, bearer token or browser session). Actions that write or delete data need the user's confirmation. See [Run an action](#run-an-action-executor-and-replay).

### Storage and versions

The app keeps catalogs in MongoDB. Every save that changes the actions makes a new version; old versions are kept. Saving the same content again does not make a new version. The JSON files are the export of a version (their `catalog.json` says which one).

## Project layout

```
backend/    Python 3.12 + FastAPI + uv (discovery, verification, executor, agent, API)
frontend/   React + TypeScript + Vite
catalog/    the generated catalog (JSON) and the verification report
evidence/   redacted captures, replay records and the end-to-end report
docs/       architecture, screenshots
```

## Run it

### With Docker (recommended)

```bash
cp .env.example .env        # fill in your keys; .env is git-ignored
docker compose up --build
```

- UI: http://localhost:5173
- API health: http://localhost:8000/api/health (MongoDB + catalog status)
- First start: with an empty database, the committed catalogs and evidence are loaded (`SEED_CATALOG=true` in `docker-compose.yml`). To start from nothing instead, set `SEED_CATALOG=false`, or run `docker compose down -v` to drop the data and start again.

Ports busy? Set other host ports: `API_PORT=8100 UI_PORT=5273 docker compose up --build`.

**Dev mode** (for changing the code): `docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build`. It mounts `backend/src` and `frontend/src`: the API reloads when a Python file changes and Vite updates the UI, with no rebuild. A plain rebuild after a code change is also fast (about 3 s): the Dockerfile installs Chromium before it copies the code, so the browser stays in the build cache.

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
uv run agentcatalog export [--version N]            # MongoDB -> JSON files + redacted captures
uv run agentcatalog discover-private app.har --url https://www.brevo.com   # private actions from a HAR
uv run playwright install chromium                  # once, for the recorder
uv run agentcatalog record https://app.brevo.com --url https://www.brevo.com --ai-steps 40
uv run agentcatalog run get_account_permissions        # run one action with the connected account
uv run agentcatalog e2e --api http://localhost:8000    # end-to-end check on a real account, then export
uv run pytest -q                                    # MongoDB tests are skipped if no MongoDB is running
uv run pytest -q -m "not slow"                      # skip the 8 real-browser tests (~25 s instead of ~65 s); CI runs all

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
| `GET` | `/api/catalogs/{product}/actions/{id}/inputs` | The action's input JSON Schema and a skeleton with the required fields (for the run form). |
| `POST` | `/api/catalogs/{product}/verifications?version=` | Compare a version with the official spec now; saves and returns the report. |
| `GET` | `/api/catalogs/{product}/verifications/latest` | Latest report (also made at the end of every discovery run). |
| `GET` | `/api/connections/options?product_url=` | Login methods for a product: API methods and the browser login page. |
| `GET` | `/api/connections/{product}` | Connection status (no secrets: masked hint, cookie names, expiry, last test). |
| `PUT` | `/api/connections/{product}/api-key` | `{method_id, api_key}` or `{method_id, use_env: true}`: test, then save encrypted. |
| `PUT` | `/api/connections/{product}/session` | `{curl, hours, product_url?}`: a GET request copied from the signed-in app; test, then save encrypted. With no catalog yet, `product_url` gives the product's domain. |
| `POST` | `/api/connections/{product}/test` | Test the saved credentials again. |
| `DELETE` | `/api/connections/{product}` | Disconnect: delete the saved secrets. |
| `POST` | `/api/discoveries/private` | `{product_url, mode: "ai"\|"links", max_steps, max_pages, max_minutes, replace}`: explore the web app with the connected session. Returns the run (`202`). |
| `GET` | `/api/discoveries/{id}/events` | Live progress (Server-Sent Events): one `progress` event per run event, then `end`. |
| `POST` | `/api/catalogs/{product}/actions/{id}/run` | `{inputs, route, confirm, check, auto_check, by_fresh_agent}`: run the action over HTTP with the connected account, check the result, save the replay. Returns the redacted replay record. |
| `GET` | `/api/replays/{product}?action_id=&limit=` | Replay records, newest first. |
| `GET` | `/api/replays/{product}/{replay_id}` | One replay record. |
| `POST` | `/api/chats` | `{product}`: a new chat (a fresh agent). `503` without an LLM key. |
| `GET` | `/api/chats/{id}` | The chat: steps (messages, searches, tool loads, action runs with outcome and evidence) and pending approvals. |
| `POST` | `/api/chats/{id}/messages` | `{text}`: the agent works until it answers or needs an approval. |
| `POST` | `/api/chats/{id}/confirm` | `{approve}`: run (or decline) the pending actions; the agent goes on. |
| `POST` | `/api/discoveries/private/har?product_url=&replace=` | Body: a HAR file (max 50 MB). Returns the run (`202`). |
| `GET` | `/api/health` | MongoDB and catalog status. |

Interactive docs: http://localhost:8000/docs

Discovery only calls public internet addresses. Every request, redirects included, is checked: `localhost`, private networks, Docker service names and cloud metadata addresses are blocked.

## Known gaps and trade-offs

- **Private writes**: exploration never submits forms, so it does not change data by itself; private write actions come from the requests the web app *tried* to send (held back, not sent, so their answers are unknown) or from a HAR where a change is made on purpose. In Brevo 4 private writes have a capture, a fresh-agent replay and a passing check (see the table above). The HARs for the views and the Apple MPP setting were recorded by a scripted headless browser with the connected session (the same one the explorer uses), not by hand. `update_apple_mpp_setting` (`PATCH /segment/settings/apple-mpp`) ran but stays `unverified`: the web app sends it with no body (it flips the setting), so there is no sent value to read back. A contacts table view cannot be deleted in the web app, only removed from the tabs (it stays as a hidden view), so test views stay hidden in the account.
- **Stable ids**: a new HAR used to let the LLM rename actions it had already named (`get_contacts_settings` -> `get_contact_settings`), which cut them off from their replays, and its "noise" verdict removed proven actions. Now an endpoint already in the catalog keeps its id, and only "start fresh" removes what another capture found.
- **Replay summary**: an action shows its latest run, except that a passing run by hand (the Run button, a check) does not hide a fresh agent's pass; a failure always shows.
- **Effect by method**: an action's effect (read / write / delete) comes from its HTTP method, so a `POST` search is a "write" and asks for approval.
- **`both` actions through the web app** send path values only: the web app's own query and body fields are not known well enough to send the public inputs there.
- **Control values**: a private write's body schema keeps examples of the fixed words the web app sent (`"action": "CONTACT_DELETE"`), because an agent cannot guess them; never values of keys that can hold personal data or typed text, capitalized words or long numbers. Only the values seen in a capture are known: a HAR with a delete teaches `CONTACT_DELETE`, not the other actions of the same route.
- **Read-back checks** need REST-like paths (`POST /things` + `GET /things/{id}`, or a settings page: `PATCH /settings` + `GET /settings`), or a bulk route that names a delete and sends an id list (the item must then read 404); otherwise the caller gives its own check, or the result is `unverified` (for example a Brevo contact attribute: there is no read action for one attribute).
- **Sessions** come from a copied cURL and expire (1 to 24 hours); apps that keep their token in browser storage instead of cookies need the HAR or the recorder. No automated login (2FA, captchas).
- **Exploration** finds what pages load and what clicks reveal; deep flows (wizards, pages behind a form) need a recording. The safety policy is word- and URL-based in several languages: it is a strong filter, and the network guard (writes held back) is the last layer.
- **Redaction is conservative**: it hides more than needed (every value inside an `address` or `organization` object, a cookie value used as a word), so some evidence is harder to read. A few replay records made before a fix show `email-***-backend` in a host name.
- **LLM**: OpenAI only (`gpt-5.4` by default; smaller models were too weak for the agent). The chat agent uses the Responses API with reasoning (`LLM_REASONING_EFFORT`, default `medium`); exploration and naming use structured outputs with `temperature: 0`. Without a key, exploration and naming use rules and the chat agent is off.
- **Replay numbers depend on the account**: a new free account has no workflows, deals, loyalty programs or campaigns, so 53 public reads had no real id to use, and the free plan refuses about 20 more. A test account with sample data would raise the number; I did not create data only to inflate it.
- **One product at a time** in the UI (the backend and the CLI are multi-product).
- **Spec quirks are kept**: an empty `oneOf` in the Brevo spec is ignored only when inputs are validated; the catalog keeps the spec as it is.

## What I would do with more time

- **Auto-discovery of private writes ("submit, but hold back")**: tried and not merged (PR #23, closed). The explorer filled forms with test values, clicked save / create, and the network guard held the write and answered a fake `200 {}`. Two real runs on Brevo: **80 writes held, nothing reached the account** (counts of lists, contacts, companies, campaigns, segments and templates unchanged), and +24 private reads found. But no new private *write*: in Brevo's side-panel forms the LLM clicked something else ("Dismiss", an autocomplete suggestion) instead of "Criar lista". The safety part of that work is kept (writes held for any domain, WebSockets and service workers blocked). Next: find the submit button from the form's own DOM (the footer of the dialog that holds the filled fields) instead of letting the LLM pick it, and never type in comboboxes.

- **Private writes at scale**: today one private write is captured from a HAR made on purpose. Next: a "record one change" flow in the UI (start, do the change in the product, stop), CSRF token handling for products that need one, and a check that the captured write is the one the user meant.
- **Sessions without copying cURL**: a sign-in flow in a browser the app controls, with refresh before the session expires, and OAuth where the product offers it.
- **More replay coverage**: create sample data first (a workflow, a deal, a campaign draft) so the reads that need an id can run, and generate write scenarios from the catalog (create + read back + delete) instead of writing them by hand.
- **Plan and execute**: the app runs the approved plan and fills the ids from each step's result, instead of the model calling every step.
- **`both` actions through the web app** with their full query and body, learned from more captures.
- **More LLM providers** (the client is one small module) and the token cost of each chat in the UI (the API already returns it).
- **Several products in the UI** (the backend and the CLI already handle more than one).

## Configuration

All config comes from environment variables; see `.env.example`.
No API keys, passwords or session data are stored in this repository.
