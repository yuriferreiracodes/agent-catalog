# agent-catalog

An AI-powered system that discovers public APIs and private product actions, validates them, and builds a catalog that AI agents can use to execute actions.

Built for any SaaS product; [Brevo](https://www.brevo.com) is the target system used to develop and test it.

> Status: work in progress. Public discovery and its verification work; private action capture/replay, the web UI and the chat agent are next.

## How it works (so far)

1. **Public discovery** (`agentcatalog discover <product-url>`): finds the product's developer docs (common subdomains, homepage links, `llms.txt`), follows links to OpenAPI/Swagger documents (including HTML pages that index several specs) and turns every operation into a catalog action with its full parameters, request schema and response schemas. Nothing in the code is Brevo-specific.
2. **Verification** (`agentcatalog verify`): downloads the official spec again and compares it with the catalog on disk, action by action and schema by schema. `$ref`s on the official side are followed lazily by a different code path than the extractor's, so an extraction bug shows up as a mismatch instead of being copied to both sides. Tests break the catalog on purpose (13 kinds of errors) to prove the check fails when it should.

Current result for Brevo: 324/324 documented operations, 0 mismatches ([report](catalog/verification/public-vs-openapi.md)).

## Catalog format

- `catalog/catalog.json`: metadata (auth methods, spec sources) + one summary line per action. This is what an agent searches.
- `catalog/actions/<id>.json`: one full action (method, path, parameters, request body schema, response schemas per status, visibility `public` / `private` / `both`, sources, replay status). An agent loads only the action it is about to execute.

## Run it

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run agentcatalog discover https://www.brevo.com
uv run agentcatalog verify
uv run pytest
```

Configuration lives in `.env` (git-ignored); see `.env.example`. No API keys, passwords or session data are stored in this repository.
