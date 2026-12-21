# agent-catalog

Discover what a user can do in a SaaS product — both the documented API and the private actions behind the signed-in web app — and turn them into a catalog an AI agent can run.

Built to work on products it has never seen; [Brevo](https://www.brevo.com) is the product used to build and test it. Design and trade-offs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**In short (Brevo, free account):**

- **Public API:** 335/335 official operations, every schema exact, checked by an independent verifier in CI ([report](catalog/brevo/verification/report.md)).
- **Private actions:** 80 found in the signed-in web app, each with a redacted capture; 71 replayed by a fresh agent (67 reads, 4 writes) ([captures](evidence/brevo/captures)).
- **Fresh agent:** 167 of 415 actions passed in a new chat that knows only the catalog, each write checked in Brevo ([summary](evidence/brevo/replay-batch/summary.md)).
- **End-to-end:** the Eduardo request passes, checked in Brevo outside the agent ([report](evidence/brevo/e2e/report.md)).
- **Generic:** the same discovery on Resend, Twilio and MailerLite: 100% exact ([Other products](#other-products)).

## Quickstart

```bash
git clone https://github.com/yuriferreiracodes/agent-catalog.git
cd agent-catalog
cp .env.example .env            # add OPENAI_API_KEY (for the explorer and the chat agent)
docker compose up --build
```

- UI: http://localhost:5173
- API: http://localhost:8000 (health at `/api/health`, docs at `/docs`)

On the first start the backend loads the committed Brevo catalog (415 actions), the captures, the replay records and the last verification, so every page has data at once. No account is needed to browse. To add your own account, use the **Connections** page.

## Results (Brevo)

| | |
| --- | --- |
| Catalog | **415 actions**: 321 `public` (documented API only), 14 `both` (documented, and the web app uses the same action), 80 `private` (only in the signed-in web app) |
| Public API coverage | **335/335** official operations (both Brevo specs together), 100% exact, 0 mismatches, 0 missing, 0 duplicates ([report](catalog/brevo/verification/report.md)). Checked by an independent verifier, live in CI. |
| Private actions | found by an AI-guided explorer in the real web app (reads) and from HARs of changes made on purpose (writes), named and classified by an LLM, each with a redacted capture ([captures](evidence/brevo/captures)) |
| Fresh agent | a new chat that knows only the catalog ran public and private actions over HTTP with my account. Every private endpoint refused the same call **without** the session (HTTP 401/403). [End-to-end report](evidence/brevo/e2e/report.md), [replays](evidence/brevo/replays). |
| Replay | **167 of 415 actions** passed with a fresh agent as last run: 128/206 reads (67/75 private, 12/13 both, 49/118 public) and 39 writes (34 public, 1 both, 4 private). Each write is checked by a read in the product, and every test item was deleted. Most of the rest need an item a new free account does not have, or a paid plan ([why](#what-did-not-pass-and-why)). The numbers come from the catalog, the same as the UI: [summary](evidence/brevo/replay-batch/summary.md). |
| Safety | writes need approval (agent, UI, API), exploration never sends a write, credentials only go to the product's own domain, no keys, passwords or session data in the repo (personal data: see [Known gaps](#known-gaps-and-trade-offs)) |

## Other products

Discovery has no Brevo-only code. To check it, I ran public discovery on products the app had never seen, from a clean clone (2026-12-20). Each catalog was compared with the product's own spec by the verifier:

- **Resend** (`https://resend.com`): the spec was found from the URL alone. **83 actions, 100% exact**, PASS.
- **Twilio** (`https://www.twilio.com`): the site does not link its specs (they are on GitHub), so nothing was found from the URL alone. With the spec URL (Discovery > Advanced, `twilio_api_v2010.json`): **197 actions, 100% exact**, PASS.
- **MailerLite** (`https://www.mailerlite.com`): the spec was found from the URL alone (`api.mailerlite.com/swagger.json`). It is **Swagger 2.0**: it is read as OpenAPI 3.0, and the verifier reads the original 2.0 file with its own code. **6 actions, 100% exact**, PASS (run again on 2026-12-19).

Only public discovery was run (private discovery needs an account). These catalogs are not committed. To run it: **Discovery > Start discovery** with the product URL, or `uv run agentcatalog discover <url>`.

## Walk through it

After the Quickstart, open http://localhost:5173:

1. **Overview** — catalog counts, public API coverage, the public / private / both split, and the private actions a fresh agent replayed (with evidence). **Verify now** downloads the official specs again.
2. **Connections** — enter `https://www.brevo.com`. The app finds the login methods. **API key** (public actions): paste your Brevo key, or put `BREVO_API_KEY` in `.env` and click **Use the key from the server environment**; the page says which key and where to get it. **Browser session** (private actions): **Sign in in a window** opens the login page in a window inside the app; sign in as usual and the app keeps the session by itself (or paste one request as cURL). This works before any discovery.
3. **Discovery** — **Start discovery** builds the public catalog from `https://www.brevo.com` with live progress (about a minute). **Private discovery > Explore with my session** runs the AI explorer; writes are held back, so your data does not change.
4. **Action Catalog** — filter **Public / Private / Both**, open an action, **Run action** (for example a private one like `get_account_permissions`).
5. **Agent Chat > New chat** — *"Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list"*. The agent reads first, shows its plan, runs it after one **Approve**, and shows how each result was checked.
6. **Replay the catalog on your account** (optional, costs LLM tokens) — `cd backend && uv run agentcatalog replay-batch`: fresh agents run every read action, and the Overview and Catalog then show your results. Writes and costs: see [Batch replay](#verifying-it-yourself).

Or run the whole flow at once: `cd backend && uv run agentcatalog e2e --api http://localhost:8000` (add `--allow-writes --cleanup` for the Eduardo request).

## How it works

1. **Public discovery** (`discover <url>`): finds the product's developer docs (common subdomains, homepage links, `llms.txt`), follows links to OpenAPI documents (including pages that index several specs), and turns every operation into an action with its full parameters, request schema and response schemas. Nothing is Brevo-specific.
2. **Verification** (`verify`): downloads the official spec again with its own code and compares it with the catalog, action by action and schema by schema. The `$ref` walking is a separate code path from the extractor's, so an extraction bug shows up as a mismatch instead of being copied to both sides. It also checks each action's server URL and request content type. Tests break the catalog on purpose (17 kinds of error, and 5 more on a Swagger 2.0 spec) and check that the report names the part that was broken. CI runs it live on every PR. Swagger 2.0 is read too (converted to 3.0 for extraction; the verifier reads the original). (Brevo publishes two OpenAPI files; the catalog holds both together, see [ARCHITECTURE.md](docs/ARCHITECTURE.md#which-spec-is-the-reference).)
3. **Private discovery**: records the signed-in web app's own network calls and turns them into `private` actions (or marks public ones `both`), with a redacted capture for each.
4. **Executor and replay**: runs any action over HTTP (httpx) with the connected account, checks the result in the product, and saves the evidence.
5. **Chat agent**: a fresh agent that finds actions in the catalog, loads them as tools, runs reads, and asks before writes.

## Web UI

Everything can be done in the browser. A collapsible sidebar holds the pages; the header shows the product and its connection. The page is in the URL (`#/catalog`), so reload and back work. Every number on screen comes from the API — nothing is estimated.

| Page | What you can do |
| --- | --- |
| **Overview** | The review criteria on one page: catalog actions, public API coverage (335/335), private actions replayed by a fresh agent (with evidence), the public / private / both split, and the last verification. **Verify now** runs the verifier again. |
| **Connections** | The product URL and the login methods found (API key, OAuth2, browser session). API key and session in separate panels: status, expiry, last test, masked hints only — never keys, cookies or tokens. Test, replace or disconnect. |
| **Discovery** | Tabs for public (product URL; spec URL under Advanced) and private discovery (AI exploration and HAR import). Live progress (Server-Sent Events) with stages, elapsed time and actions found. |
| **Action Catalog** | A table with search, Public / Private / Both, category, effect and replay filters. Click a row for a drawer with the call, schemas, auth, sources, the last run with its evidence, and **Run this action**. |
| **Agent Chat** | New chat starts a fresh agent. Every search, loaded tool and run is shown, with the route (public API or web app session), the result, the check and the redacted evidence. A change shows a plan first; one **Approve** runs it. The key lives in the server `.env`, never in the browser. |

| Overview | Action Catalog |
| --- | --- |
| ![Overview](docs/screenshots/overview.png) | ![Catalog](docs/screenshots/catalog.png) |
| **Discovery** | **Agent Chat** |
| ![Discovery](docs/screenshots/discovery.png) | ![Chat](docs/screenshots/chat.png) |

## Connect an account

The app shows how a product lets users sign in, then connects your own account.

- **Login methods**: API methods come from the spec's `securitySchemes`; the browser login page is found from the "Log in" link on the homepage.
- **API key**: paste it, or use `<PRODUCT>_API_KEY` from the server `.env` (for example `BREVO_API_KEY`). The app tests it with one read-only call and saves it only if the call works.
- **Browser session**: two ways, the same check.
  - **Sign in in a window**: the backend opens Chromium on a virtual screen (TigerVNC) and shows it in a modal through noVNC (port 6080, this machine only). You sign in as usual; the app never types or clicks. It watches the window's network calls, and the first signed-in GET to the product's domain that returns data is tested and saved. Then the window closes.
  - **Paste a cURL**: copy one Fetch/XHR GET request from DevTools > Network as cURL and paste it.
  - Either way the app keeps only the cookies and auth headers, and accepts the session only if the request returns data **with** them and **fails without** them. Sessions expire after 1–24 hours.
- **Secrets**: stored encrypted (Fernet) in `DATA_DIR` (git-ignored; a Docker volume), never in MongoDB, the catalog, evidence, logs or API answers. MongoDB keeps only the method, a masked hint, cookie names, expiry and the last test. **Disconnect** deletes them.

## Private discovery

Finds what a signed-in user can do that the public API does not offer. Three ways to capture the web app's network calls, one pipeline after:

1. **Explore with my session** (UI, or `POST /api/discoveries/private`): a headless Chromium opens the app with the session cookies. An LLM looks at each screen and picks the next step (`open` / `click` / `back` / `done`), like a curious user; without a key, a rule-based explorer does the same loop. Every write call, to any domain, is **held back and not sent**, so no data changes.
2. **Upload a HAR** (UI, or `discover-private FILE.har --url URL`): use the app with DevTools open, save the HAR. Use this to capture writes on purpose. The file is read in memory and never stored.
3. **Record in a visible browser** (`record <app-url> --url <url> --ai-steps 40`): sign in, watch the explorer, then click around yourself. `--cdp` uses your own Chrome (for logins that block automated browsers).

The exploration is bounded by a product-agnostic safety policy (the LLM proposes, the policy decides): it never types or submits, never clicks anything that looks destructive or costly, and the network guard holds every write as a last layer. Full policy: [ARCHITECTURE.md](docs/ARCHITECTURE.md#exploration-safety-policy).

The pipeline (nothing product-specific): filter the product's own API calls → group into endpoints (`method + host + path template`, ids become parameters) → infer query, request and response JSON Schemas from samples (shape only) → deduplicate → an LLM names, describes, classifies and marks noise (it sees a value-free outline only) → classify public / private / both → write one redacted capture per action. `agentcatalog verify` scans the evidence and fails if anything looks like a secret.

## Run an action

A catalog action runs over HTTP only, never by clicking in the product:

```bash
docker compose exec backend agentcatalog run get_account_permissions --product brevo
docker compose exec backend agentcatalog run contacts_get_contacts --inputs '{"query": {"limit": 1}}' --show
```

or `POST /api/catalogs/{product}/actions/{id}/run`.

1. **Nothing is sent until** a write has `confirm: true`, the inputs match the action's JSON Schema, a credential is held, and the URL is on the product's own domain (a key or cookie never goes anywhere else).
2. **Run**: public actions use the API key; private actions use the saved session. A `both` action uses the API key when present, otherwise the web app endpoint.
3. **Errors are explained** so an agent can fix its inputs (`auth_failed`, `not_signed_in`, `http_error` with the product's message, `timeout`). Reads retry once on 429/5xx; **writes are never sent twice**.
4. **Check the result in the product**: after a write, another catalog action reads it back — create → `GET` the new id, update → the sent values read back, delete → 404. The pair is found from the path shape, so it works for any product. A write with no possible check is `unverified`, not `passed`.
5. **Evidence**: every sent call becomes a redacted replay record (same redaction as captures), and the action gets its latest `replay` status.

## Chat agent

**Agent Chat > New chat**. A new chat knows only the catalog — no discovery context, no memory of other chats. Its replays are marked `by_fresh_agent: true` with the chat id; the server sets this only for runs from a chat (a client cannot), so a run from the CLI or the catalog page is never counted as a fresh agent. The open chat comes back after a page reload.

- **Actions become tools as the chat goes on.** A catalog has hundreds of actions — too many tools for one call. The agent starts with `search_actions(query)` and `use_actions(ids)`; each action it loads becomes a real tool whose parameters are the action's input schema (up to 12 at a time).
- **Reads run at once. Anything that changes data waits for the user** (**Approve and run** / **Decline**). The check is in code, not in the prompt. An approved plan runs each of its steps once: a step cannot run again without a new approval.
- **Grounding** (`agent/grounding.py`): every id in a write must come from a result in the chat, and when the user names an item ("the Newsletter **list**"), the id must point to the item with that name — otherwise the call goes back to the model once. The plan is checked the same way before the user sees it. A read is checked too: an id it sends (also a short path id like `{pid}`) must come from the chat or from the user, or the read is not sent. Not product-specific.
- Models, one per job (each one chosen by a [model check](evidence/brevo/model-check/report.md)):
  - **Chat agent and replay: `LLM_MODEL`**, default `gpt-5.4-nano` with reasoning `medium`. On 3 known questions: `gpt-5.4` 6/6, `gpt-5.4-nano` 6/6 at about 1/8 of the cost, `gpt-5.4-mini` 5/6, `gpt-5.4-mini` with reasoning `low` 4/6 (one wrong answer). Keep reasoning at `medium`. Older models (`gpt-4.1-mini`) missed easy facts.
  - **Private discovery: `LLM_DISCOVERY_MODEL`**, default `gpt-5.4` (naming web app calls, dropping noise, public/private links, AI exploration). Naming the 114 saved captures again, `gpt-5.4-nano` dropped 59 of 93 endpoints as noise; `gpt-5.4` dropped 6 and kept 12 of 14 links. Discovery runs rarely, so the stronger model costs cents.

Example (live): *"Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list"* on an account with no "Newsletter" list. The agent reads the lists, the folders and the contact first. Then it shows **one plan**, with no question in text: create "Newsletter" in the existing folder, create Eduardo, add him to the list (or 2 steps, with the list given when it creates the contact). One **Approve** runs it, and each result is read back.

- **5 of 5 live runs passed** with `gpt-5.4` (reasoning `medium`, 36–47 s per run, before the default became `gpt-5.4-nano`), on a real account with the test contact and list deleted after each run. Checked in the product each time: one "Newsletter" list with 1 member, Eduardo exists, no new folder. These runs were by hand, not saved as evidence: see [PR #16](https://github.com/yuriferreiracodes/agent-catalog/pull/16).
- `agentcatalog e2e --allow-writes --cleanup` runs the same request once and checks it outside the agent: [last report](evidence/brevo/e2e/report.md) (PASS).

## Catalog format

One folder per product, so the same tool can hold several products:

- `catalog/<product>/catalog.json` — metadata (auth methods, spec sources, version, content hash) and one summary line per action. This is what an agent searches.
- `catalog/<product>/actions/<id>.json` — one full action (method, path, parameters, request body schema, response schemas per status, visibility, sources, replay status). An agent loads only the action it is about to run.
- `catalog/<product>/verification/report.md` (and `.json`) — the `verify` report: coverage by category, missing, extra, mismatches and duplicates.

An agent sends one input object grouped by where each value goes: `{"path": {...}, "query": {...}, "header": {...}, "body": ...}`, validated against the schema before any request. Credentials are never in the catalog — they are added at the end. Catalogs live in MongoDB with versions (a new version only when actions change); the JSON files are the export of a version.

## Verifying it yourself

**End-to-end** — uses the running app only through its HTTP API, like the UI, then exports the catalog and evidence:

```bash
cd backend
uv run agentcatalog e2e --api http://localhost:8000                     # read-only
uv run agentcatalog e2e --api http://localhost:8000 --allow-writes --cleanup   # the Eduardo request
```

It checks that the connection works, that the public catalog still matches the official spec, that a fresh agent answers with public and then private actions (each private endpoint then refuses the same call without credentials), and — with writes — that Eduardo really exists and is in a list named "Newsletter", read back independently of the agent. Report: [evidence/brevo/e2e/report.md](evidence/brevo/e2e/report.md).

**Batch replay** — measures how much of the catalog a fresh agent can really run, 10 read actions per new chat (writes always declined).

Before you start: the app is running, and your account is connected on the **Connections** page (the API key for public actions, the browser session for private actions). Without them, actions come back `not connected`. The status in the catalog then shows *your* last run; until you run it, you see the runs that came with the repo.

```bash
uv run agentcatalog replay-batch --limit 10          # a small run; the report shows the LLM token cost
uv run agentcatalog replay-batch                     # all read actions (~15 min, about US$ 0.45 with gpt-5.4-nano)
uv run agentcatalog replay-batch --ids contacts_get_lists,get_utm_settings   # run some again
```

Write scenarios **change your account**: each one creates a test item, changes it and deletes it (checked: the item reads back 404). None sends email or SMS. Run them only on a test account:

```bash
uv run agentcatalog replay-batch --writes scenarios/brevo-writes.json           # 9 public scenarios
uv run agentcatalog replay-batch --writes scenarios/brevo-private-writes.json   # 3 private settings, put back after
uv run agentcatalog replay-batch --writes scenarios/brevo-writes-more.json      # 19 more (many need a paid plan)
```

If a scenario stops before its delete, the report says `CHECK BY HAND` and gives the test name (it starts with `replaytest`).

### What did not pass, and why

Last full run on 2026-12-20, `gpt-5.4-nano`, catalog v26.

- **Not run:** most reads need an id the new account does not have (no workflow, deal or loyalty program), and the agent never invents one (a read with an id the chat never showed is not sent).
- **Failed:** mostly the free plan or the account refuses the call: consent groups off, custom roles only for enterprise, external feeds 403, senders need an authenticated domain (DMARC). `deals_get_adeal` is `failed` only because its last check ran after the test deal was deleted (404).
- **`unverified`:** HTTP 2xx, but there is nothing to read back (link/unlink, batch update, validate).
- **Not tried on purpose:** writes that send email or SMS, or need a paid plan (see [Assumptions](#assumptions)).
- **Wrong inputs from the model:** with `gpt-5.4-nano`, a few reads failed because the model chose a wrong value, also on a second try: `companies_get_all_companies` (`page=0`), `transactional_emails_get_transac_emails_list` (no filter), `list_attribute_rules` (a wrong `objectType`). The two `balance_*` reads failed with a made-up id before reads were checked; now such a read is not sent, and their status keeps that last real run.
- In an earlier run the deal scenario stopped after the update, so the test deal was deleted by hand through the chat. Actions not run again keep their last run (some with `gpt-5.4`); each batch report names its model.

Each run writes one line per action (result, reason, evidence), and `summary.md` keeps the latest result per action: [evidence/brevo/replay-batch](evidence/brevo/replay-batch). When an action is not run, the agent's own reason is kept (for example "0 workflows, so no real workflowId"); it cannot invent an id: the read is not sent.

## Project layout

```
backend/    Python 3.12 + FastAPI + uv (discovery, verification, executor, agent, API)
frontend/   React + TypeScript + Vite
catalog/    the generated catalog (JSON) and the verification report
evidence/   redacted captures, replay records and the end-to-end report
docs/       architecture, screenshots
```

## Run it without Docker

Requires [uv](https://docs.astral.sh/uv/), Node 22 and MongoDB on `localhost:27017`.

```bash
cd backend
uv sync
uv run uvicorn agentcatalog.api.app:app --reload          # API on :8000
uv run agentcatalog discover https://www.brevo.com        # find specs, save a version, export files
uv run agentcatalog verify                                # compare with the official spec
uv run agentcatalog run get_account_permissions           # run one action with the connected account
uv run agentcatalog e2e --api http://localhost:8000       # end-to-end check, then export
uv run pytest -q -m "not slow"                            # fast tests (~25 s); CI runs all

cd ../frontend
npm ci
npm run dev                                               # UI on :5173
```

Other commands: `import`, `export`, `versions`, `diff OLD NEW`, `discover-private FILE.har`, `record`, `replay-batch`, `relink` (check the public/private links again from the saved captures, no network). Dev mode (code reload, no rebuild): `docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build`.

## API

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/api/discoveries` | Start a public discovery. `{"product_url", "spec_urls": []}` (spec URL optional). |
| `GET` | `/api/discoveries` | The last runs (the Discovery page shows the last one again after a reload). |
| `GET` | `/api/discoveries/{id}` | One run: status, progress events, result. |
| `GET` | `/api/catalogs` | Latest catalog version of each product. |
| `GET` | `/api/catalogs/{product}/actions?visibility=&q=&limit=&offset=` | Search actions (filter and text search), page by page. |
| `GET` | `/api/catalogs/{product}/actions/{id}` | One full action with its schemas. |
| `POST` | `/api/catalogs/{product}/verifications` | Compare a version with the official spec now. |
| `GET` | `/api/connections/options?product_url=` | Login methods for a product. |
| `PUT` | `/api/connections/{product}/api-key` | Test, then save an API key encrypted. |
| `PUT` | `/api/connections/{product}/session` | Test, then save a session (copied cURL) encrypted. |
| `POST` / `GET` / `DELETE` | `/api/connections/{product}/browser-login` | Open the sign-in window, follow it, cancel it. |
| `POST` | `/api/discoveries/private` | Explore the web app with the connected session. |
| `GET` | `/api/discoveries/{id}/events` | Live progress (Server-Sent Events). |
| `POST` | `/api/catalogs/{product}/actions/{id}/run` | Run the action over HTTP, check it, save the replay. |
| `POST` | `/api/chats` | A new chat (a fresh agent). `503` without an LLM key. |
| `POST` | `/api/chats/{id}/messages` | Send a message; the agent works until it answers or needs approval. |
| `GET` | `/api/chats/{id}` | One chat with its steps and pending approval. |
| `POST` | `/api/chats/{id}/confirm` | Approve or decline the pending actions. |
| `GET` | `/api/replays/{product}?action_id=&limit=&offset=` | Replay records (the evidence of each run), newest first, page by page. |
| `GET` | `/api/health` | MongoDB and catalog status. |

Full list and interactive docs: http://localhost:8000/docs. Discovery only calls public internet addresses; `localhost`, private networks and cloud metadata addresses are blocked.

## Assumptions

- **Free account.** I use a new free Brevo account, as the brief says. Some actions need a paid plan (sub-accounts, loyalty, SMS credits, WhatsApp). They are in the catalog, but they cannot pass a replay here.
- **"Replayed" means a fresh agent.** An action counts only when a new chat, with only the catalog, runs it and the result is checked. A direct call does not count.
- **No real messages.** The agent does not send emails, SMS or campaigns to real people in tests. Those actions are in the catalog, but not replayed.
- **Test data is deleted.** Write tests make items with a test name and delete them after. I did not keep data only to make the numbers bigger.
- **Both specs are the reference.** Brevo has two official specs. The catalog is the union, and each action is checked against the spec it came from.
- **Private means the web app.** A private action is a call the signed-in web app makes that the public API does not have. If the public API does the same thing, it is `both`.
- **One product at a time in the UI.** The backend and the CLI can hold more products.

## Known gaps and trade-offs

- **Private writes** come from held-back requests (answers unknown until a real run) or a HAR where the change is made on purpose. Brevo has 4 private writes with a capture, a fresh-agent replay and a passing check. `update_apple_mpp_setting` ran but stays `unverified` (it sends no body, so there is nothing to read back).
- **`both` actions through the web app** send path values only; the web app's own query and body fields are not known well enough to send public inputs there.
- **Read-back checks** need REST-like paths (`POST /things` + `GET /things/{id}`); otherwise the caller gives its own check, or the result is `unverified`.
- **Sessions** come from the sign-in window or a copied cURL and expire; apps that keep the token in browser storage (not cookies) need the HAR or the recorder. No automated login (2FA, captchas).
- **Replay numbers depend on the account**: a new free account has no workflows, deals or campaigns, so many reads have no real id, and the free plan refuses more. I did not create data only to raise the number.
- **LLM**: OpenAI only (`gpt-5.4-nano` for the chat, `gpt-5.4` for private discovery); without a key, exploration and naming fall back to rules and the chat agent is off.
- **One product at a time** in the UI (the backend and CLI are multi-product).
- **Products that only link their spec from GitHub** need the spec URL (Twilio, see [Other products](#other-products)).
- **`get_organization_currency_2`** (the v2 billing endpoint) has no capture of its own: an id clash in private discovery gave it the capture of `get_organization_currency`. The clash is fixed in code; the action needs a new capture on the account.
- **The spec can be incomplete**: `delete_crm_attributes_id` (`DELETE /crm/attributes/{id}`) also needs `?object_type=deal`, which the spec does not list, and the list of attributes gives no `id` (the `internalName` works). The catalog keeps the spec as it is, so a fresh agent cannot delete a deal attribute; the test attribute was deleted by hand with the extra parameter. Also, the app's read-back check for `POST /crm/attributes` picks a wrong read action, so that create shows `failed` though it worked.
- **Personal data in evidence**: some replay records still hold the account owner's first and last name, and captures and replays hold the Brevo account id. No passwords, keys, cookies, emails or phone numbers. Not fixed yet.

## What I would do with more time

- **Auto-discover private writes** ("submit, but hold back"): tried (PR #23, closed). The explorer filled forms and the guard held the write; 80 writes held with nothing reaching the account, and +24 reads found, but no new private *write* (the LLM clicked the wrong element). Next: find the submit button from the dialog's own DOM instead of letting the LLM pick it.
- **Record one change in the UI** (start, do the change, stop) with CSRF handling, instead of one HAR per private write.
- **Session refresh** before it expires, and OAuth where offered.
- **More replay coverage**: create sample data first (a workflow, a deal, a draft) so the reads that need an id can run.
- **More LLM providers** (the client is one small module) and the token cost of each chat in the UI.
- **Several products in the UI** (the backend and CLI already handle more than one).

## Configuration

All config comes from environment variables; see `.env.example`. No API keys, passwords or session data are stored in this repository.
