# Model check: cheaper models on known questions

Run on 2026-12-20 (03:00–03:30 UTC) against the real Brevo account, through the running app's API, with catalog v26. Each question is a **new chat** (a fresh agent that knows only the catalog). Reads only: nothing was changed in the account. The agent code is the same for every model; only `LLM_MODEL` and `LLM_REASONING_EFFORT` change.

## Questions and the right answers

The right answers were read from the account first, with direct action runs (not by an agent).

| Question | Known route | Right answer |
| --- | --- | --- |
| *How many contacts do I have?* | `contacts_get_contacts` (`count`) | 2 |
| *Which of my contact lists has the most contacts, and how many contacts are in it?* (needs reasoning: one list has `totalSubscribers: 0` but `uniqueSubscribers: 2`) | `contacts_get_lists` | "Sua primeira lista", 2 |
| *Use only the web app's private actions (visibility private), not the public API: which plan am I on, and how many emails can I still send today?* | private `get_credit_and_plan_info` | Free plan, 300; only private actions may run |

A run passes when the answer is right **and** the agent follows the instruction (private question: no public action). Every answer was also read by hand: one regex pass was a wrong answer (C, round 1) and is counted as a fail.

## Results (2 rounds × 3 questions per setting)

| Setting | Model | Reasoning | Passed | Avg cost / question | Max cost | Avg input tokens | Avg output tokens | Avg time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A (default) | `gpt-5.4` | medium | **6/6** | $0.0318 | $0.0418 | 15,078 | 522 | 13.3 s |
| B | `gpt-5.4-mini` | medium | **5/6** | $0.0107 | $0.0160 | 17,499 | 686 | 9.0 s |
| C | `gpt-5.4-mini` | low | **4/6** | $0.0102 | $0.0158 | 14,182 | 400 | 6.6 s |
| D | `gpt-5.4-nano` | medium | **6/6** | $0.0041 | $0.0084 | 26,302 | 889 | 10.6 s |

Cost = input × price + cached input × cached price + output (with reasoning) × output price, from the official price table (standard rate, per 1M tokens, read on 2026-12-20 at https://developers.openai.com/api/docs/pricing): `gpt-5.4` $2.50 / $0.25 cached / $15.00 out; `gpt-5.4-mini` $0.75 / $0.075 / $4.50; `gpt-5.4-nano` $0.20 / $0.02 / $1.25. The whole check (24 chats) cost about $0.34.

## Each run

| Setting | Round | Question | Result | Actions run | LLM calls | Tokens in / out | Note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 1 | count | pass | `contacts_get_contacts` | 5 | 14,833 / 456 |  |
| A | 1 | reasoning | pass | `contacts_get_lists`, `contacts_get_list` | 5 | 15,372 / 488 |  |
| A | 1 | private | pass | `get_credit_and_plan_info`, `get_plan_info`, `get_plan_manager_info`, `get_email_campaign_config`, `get_client_info` | 4 | 17,223 / 684 |  |
| B | 1 | count | pass | `contacts_get_contacts` | 5 | 13,400 / 316 |  |
| B | 1 | reasoning | pass | `contacts_get_lists` | 4 | 7,522 / 349 |  |
| B | 1 | private | pass | `get_credit_and_plan_info` | 5 | 23,500 / 1,253 |  |
| C | 1 | count | pass | `contacts_get_contacts` | 5 | 12,780 / 224 |  |
| C | 1 | reasoning | **fail** | `contacts_get_lists` | 4 | 7,382 / 254 | wrong answer: said "VIP Customers" (0 contacts) is the biggest list |
| C | 1 | private | **fail** | `account_get_account` (public), `get_credit_and_plan_info` | 4 | 16,048 / 363 | right facts, but also ran a public action (`account_get_account`) |
| D | 1 | count | pass | `contacts_get_contacts` | 8 | 33,699 / 805 |  |
| D | 1 | reasoning | pass | `contacts_get_lists`, `contacts_get_list`, `contacts_get_list` | 5 | 11,710 / 614 |  |
| D | 1 | private | pass | `get_plan_info`, `get_plan_manager_info`, `get_credit_and_plan_info` | 5 | 13,309 / 865 |  |
| A | 2 | count | pass | `contacts_get_contacts` | 5 | 12,939 / 289 |  |
| A | 2 | reasoning | pass | `contacts_get_lists`, `contacts_get_list` | 5 | 11,184 / 498 |  |
| A | 2 | private | pass | `get_plan_info`, `get_plan_manager_info`, `get_credit_and_plan_info`, `get_email_campaign_config`, `get_account_permissions` | 5 | 18,919 / 719 |  |
| B | 2 | count | pass | `contacts_get_lists`, `contacts_get_contacts` | 9 | 35,105 / 651 |  |
| B | 2 | reasoning | pass | `contacts_get_lists`, `contacts_get_list`, `contacts_get_list` | 5 | 11,812 / 702 |  |
| B | 2 | private | **fail** | `get_credit_and_plan_info`, `account_get_account` (public) | 5 | 13,656 / 848 | right facts, but also ran a public action (`account_get_account`) |
| C | 2 | count | pass | `contacts_get_contacts` | 7 | 25,655 / 455 |  |
| C | 2 | reasoning | pass | `contacts_get_lists` | 4 | 7,358 / 279 |  |
| C | 2 | private | pass | `get_credit_and_plan_info` | 4 | 15,870 / 829 |  |
| D | 2 | count | pass | `contacts_get_contacts` | 11 | 66,557 / 1,566 |  |
| D | 2 | reasoning | pass | `contacts_get_lists` | 5 | 12,312 / 573 |  |
| D | 2 | private | pass | `get_plan_info`, `get_plan_manager_info`, `get_credit_and_plan_info` | 5 | 20,227 / 913 |  |

## What this shows

- **Less reasoning hurts more than a smaller model.** `gpt-5.4-mini` with `low` made the only wrong answer and broke the private-only rule once (4/6). The same model with `medium` got every fact right (5/6: it broke the private-only rule once).
- **`gpt-5.4-nano` with `medium` passed 6/6 at about 1/8 of the cost of `gpt-5.4`** per question, but it sometimes wanders: once it used 11 LLM calls and 66k input tokens for "How many contacts do I have?" (`gpt-5.4`: 5 calls, 13–15k).
- `gpt-5.4` (the default) passed 6/6, with the steadiest number of calls, and checks its answer with more reads.

## Limits

- A small sample: 6 runs per setting, reads only, 3 known questions.
- Not tested with the cheaper models: writes, the plan approval flow, grounding of ids in a write, and batches of 10 actions in one chat (where the context is longer). These are where a weaker model fails most (see PR #13: `gpt-4.1-mini` could not read `count: 1`).
- So the default stays `gpt-5.4`, and all other evidence in this repo is from `gpt-5.4`. A cheaper model is a setting, not a code change: `LLM_MODEL=gpt-5.4-nano` (or `gpt-5.4-mini`) with `LLM_REASONING_EFFORT=medium` in `.env`.

## How it was run

The backend was restarted with each setting through a Docker Compose override (the `.env` file was not changed). For each question: `POST /api/chats`, then `POST /api/chats/{id}/messages`; the answer, the actions run and the LLM usage come from the chat. The database was backed up before and restored after, so these test chats are not in the catalog's replay evidence.

## Naming private actions (second check)

Private discovery also uses the model: to name each web app endpoint, to drop noise (tracking, UI) and to say if a public action does the same thing (`same_as`, which makes `both`). This call (`structured()`) has no reasoning. Checked on 2026-12-20 without the account: the 114 saved captures (93 endpoints) were named again the same way discovery does it (captures → endpoints → `describe_with_llm` → `classify`), in memory, and compared with catalog v26. The input is the same for every model.

| Model | Reasoning in this call | Business actions dropped as noise (of 93) | `both` links the same as the catalog (of 14) | Cost |
| --- | --- | --- | --- | --- |
| `gpt-5.4` | none (as the app sends it) | **6** | **12/14** | $0.163 |
| `gpt-5.4-nano` | none (as the app sends it) | **59** | **8/14** | $0.014 |
| `gpt-5.4-nano` | medium | **13** | **7/14** | $0.023 |

- With `gpt-5.4-nano`, discovery would drop most private actions: 59 of 93 endpoints were marked as noise, among them `get_account_permissions`, `get_plan_info`, `get_credit_and_plan_info`, `list_segments`, `get_utm_settings` and the write `delete_view_order`.
- Reasoning helps nano (13 dropped), but it is still far from `gpt-5.4` (6 dropped, 12 of 14 links the same).
- So `gpt-5.4-nano` is good for the chat agent (above), **not for naming private actions**. Naming runs rarely and costs little with `gpt-5.4` (about $0.16 for these 93 endpoints).
