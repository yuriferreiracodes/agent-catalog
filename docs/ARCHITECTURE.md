# Architecture

agent-catalog turns a SaaS product into a catalog of business actions an AI agent can run.
It must work for products it has never seen: nothing in discovery, execution or the agent is
written for one product. Brevo is the product used to build and test it; Brevo facts live only
in data (`catalog/brevo`, `evidence/brevo`) and in the end-to-end test scenario.

## Components

```
                  ┌────────────────────────── web UI (React) ──────────────────────────┐
                  │        Overview · Connections · Discovery · Catalog · Chat         │
                  └──────────────────────────┬─────────────────────────────────────────┘
                                             │ /api (JSON, SSE)
┌────────────────────────────────── backend (FastAPI) ──────────────────────────────────┐
│                                                                                        │
│  public discovery ──► catalog ◄── private discovery ◄── recorder / AI explorer        │
│  (specs → actions)      │   ▲       (calls → actions)     (Playwright, writes held)    │
│                         │   │                                                          │
│  verifier ◄─────────────┘   └── classify: public / private / both                     │
│  (own fetch of the                                                                     │
│   official spec)        catalog ──► executor ──► product (HTTP only)                  │
│                                       ▲  │                                             │
│  chat agent (LLM tools) ──────────────┘  └──► checks (read back) ──► replay evidence  │
│                                                                                        │
│  connections: encrypted vault (API key, session) ──► executor                         │
└───────────────┬──────────────────────────────────────────────┬────────────────────────┘
                │                                              │
             MongoDB                                  files (committed)
   catalog versions, runs, captures,          catalog/<product>/ (actions, verification)
   replays, chats, connection status          evidence/<product>/ (captures, replays, e2e)
```

| Part | Code | What it does |
| --- | --- | --- |
| Public discovery | `discovery/spec_finder.py`, `openapi_extract.py`, `swagger2.py`, `public.py` | From a product URL: find developer docs, follow links to OpenAPI documents, one action per operation with every parameter, request and response schema copied as documented. Swagger 2.0 is read as OpenAPI 3.0 (every value moved, nothing invented). |
| Verifier | `verify/` | Downloads the official specs again with its own code and compares them with the catalog, action by action and schema by schema; finds duplicates; scans the evidence for secrets and personal data. Independent from the extractor on purpose: it reads Swagger 2.0 with its own code too (`verify/swagger2.py`), and checks server URLs and request content types. |
| Connections | `connections/` | Login methods of a product; API key or browser session (a sign-in window shown through noVNC, or a copied cURL), tested before saving; Fernet-encrypted vault; log redaction. |
| Private discovery | `discovery/capture.py`, `endpoints.py`, `schema_infer.py`, `describe.py`, `private.py`, `redact.py`, `evidence.py` | Network calls of the signed-in web app → product API calls → endpoints (method + path template) → inferred schemas → business actions named and classified by an LLM (or rules) → redacted captures. |
| Exploration | `discovery/recorder.py`, `ai_explorer.py`, `safety.py` | Headless Chromium with the session. Follow links, or an LLM picks the next step on each screen (structured output). A product-agnostic safety policy decides; every write call is recorded but not sent. |
| Classification | `catalog/classify.py`, `discovery/relink.py` | `public` (API only), `private` (web app only), `both` (the web app calls a documented action, matched by path or by the LLM's `same_as`). A link needs the same method and effect, and for reads at least one shared answer field; one web app endpoint links to one public action at most, and a link found before keeps its endpoint. A POST that only searches is a read. `agentcatalog relink` checks the links again from the saved captures. |
| Catalog | `catalog/model.py`, `repository.py`, `store.py`, `sync.py` | Versions in MongoDB (a new version only when actions change), JSON export sorted by id. |
| Executor | `catalog/invocation.py`, `replay/executor.py` | Action + inputs → one HTTP call. Confirmation for writes, input validation (JSON Schema), product-domain check, credentials added last, errors explained, safe retries for reads only. |
| Checks and evidence | `replay/checks.py`, `replay/service.py` | After a write, a catalog read action shows the result (create → read the new id, update → read it, delete → 404). Every sent call becomes a redacted replay record. |
| Chat agent | `agent/` | A fresh agent with two meta tools (`search_actions`, `use_actions`); loaded actions become LLM tools with their input schema; reads run, writes wait for the user's approval (in code), and each approved plan step runs once. Only runs from a chat are marked `by_fresh_agent`, with the chat id (set by the server). |
| End-to-end | `e2e.py` | The whole flow on a real account through the running app's API; report in `evidence/<product>/e2e/`. |
| Batch replay | `batch_replay.py` | Fresh agents re-run the read actions in batches, and write scenarios (create, change, delete a test item, from a data file); one line per action with its result or reason, and the LLM tokens; `evidence/<product>/replay-batch/`. |
| First start | `seed.py` | An empty database gets the committed catalogs, captures, replay records and last verification, so a reviewer sees data at once; never runs over existing data. |

## Data flow of one private action

1. The user connects a session (signs in in the app's window, or copies a cURL from DevTools). The app accepts it only if the request returns data **with** the cookies and **not without** them.
2. Exploration (or a HAR / recording) gives raw network calls. They stay in memory.
3. Calls to the product's own API become endpoints; values are inferred into JSON Schemas; the LLM sees value-free outlines and names the business action, marks noise, and says if a public action does the same (`same_as`).
4. The action is saved in a new catalog version; its capture is redacted (cookies dropped, auth headers `***`, values under sensitive keys and inside sensitive objects `***`, emails/tokens hidden, the owner's personal values hidden) and stored.
5. An agent (or the UI, or the CLI) runs it: the executor sends one HTTP request with the session, checks the answer, and saves a replay record. The end-to-end check calls the same URL once more without credentials: it must refuse.

## Which spec is the reference

Brevo publishes two OpenAPI files, and they are not the same.

- The **current docs** (`developers.brevo.com`) publish 15 specs, one per area, with **324 operations**. The docs' own `llms.txt` points to them (`openapi.json` is a page that lists the 15).
- The **older single file** (`https://api.brevo.com/v3/swagger_definition_v3.yml`, 326 operations) has 11 operations that are only there (for example `POST /transactionalSMS/sms`, `POST /contacts/batch`, create/update automation workflows, `DELETE`/`PATCH /crm/attributes/{id}`). 9 operations are only in the current docs (the `/segments` API and two product-alert deletes). Its schemas are written another way (`allOf`, examples, other operation ids).

**The catalog holds both together: 335 operations.** `spec_sources` lists the current docs first, then the older file. An operation that is in both comes from the current docs (the first source), and the older file is kept as a second source of the action. The 11 operations that only the older file has come from it.

The verifier does the same on its own: it compares each action with the spec named by the action's first source, and lists the operations that more than one spec declares as information (not an error). An action that no spec declares is an error (`extra`), and so is an operation that no action covers (`missing`).

## Exploration safety policy

AI-guided exploration (`discovery/safety.py`) is product-agnostic: it reads only what any page shows. The LLM proposes the next step; the policy decides.

- Never types, never touches form fields, never submits a form, never uploads.
- Never clicks anything whose text or link looks destructive or costly (delete, remove, send, publish, schedule, save, import, export, pay, upgrade, invite, log out...), in English, Portuguese, Spanish, French, German and Italian. Never follows links that leave the product, or go to a login page, a file, or billing / upgrade areas.
- A navigation item is tried once per run; an element whose click failed is not offered again.
- Unsafe elements are removed from what the LLM sees, and the answer is checked again (unknown ids, repeats, `open` on a button are refused).
- Limits: steps, pages, LLM calls, minutes. It stops after 8 steps in a row with no new endpoint or page, and after 3 bad LLM answers in a row.
- Pop-ups are closed, dialogs dismissed, downloads refused; if a step leaves the app, the browser goes back.
- The LLM sees page paths, titles and element texts (emails and tokens hidden) and the API paths found so far — never cookies, headers or captured data.

The network guard is the last layer: every write call (POST/PUT/PATCH/DELETE), to any domain and of any kind (fetch, form post, beacon), is **not sent**. WebSockets never connect while writes are held (a real-browser test showed `context.route` does not see them), and service workers are blocked.

## Decisions and trade-offs

- **HTTP only, no UI automation for actions.** Playwright is used for sign-in and for recording only. Actions run with httpx and the saved credentials: fast, testable, and it proves the action is a real API call.
- **The catalog is copied, not improved.** Public schemas are exactly the spec (verified 335/335). Real answers that differ from the spec are reported as schema notes when an action runs, never "fixed" in the catalog.
- **Independent verifier.** It does its own download and `$ref` walking, so an extractor bug cannot hide by being copied into the check.
- **LLM proposes, code decides.** The explorer's next step goes through `SafetyPolicy`; the agent's writes go through an approval held in code; inputs are validated against the schema before any request.
- **Writes are held during exploration.** Discovery finds write actions from the requests the web app *tried* to send, without changing data. The cost: their answers are unknown until a real run.
- **One model per job, chosen by a test.** The chat agent runs often, so it uses a small model (`LLM_MODEL`, `gpt-5.4-nano`: same answers as `gpt-5.4` at about 1/8 of the cost). Private discovery runs rarely and decides what goes in the catalog, so it uses a strong one (`LLM_DISCOVERY_MODEL`, `gpt-5.4`: the small model dropped most private actions as noise). See `evidence/brevo/model-check/report.md`.
- **Two meta tools instead of hundreds of tools.** The agent searches and loads what it needs; tool schemas stay small and the model chooses from a short list.
- **Redaction by default, checked twice.** Redaction is applied when evidence is written and again on export (idempotent), and the verifier scans the evidence with its own patterns.
- **MongoDB + committed files.** MongoDB keeps versions, runs and history for the app; the committed JSON files are the reviewable export.
- **One product at a time in the UI.** The backend is multi-product; the UI shows the first catalog.
