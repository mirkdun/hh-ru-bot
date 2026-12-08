# hh-ru-bot

Multi-platform QA job-application automation: vacancy search, filtering, personalized cover letters, controlled application batches, chat/response audits, and text reports. The original platform is hh.ru; Habr Career and Huntee are additional platform adapters.

## Layout

- `bot/` — core modules (CDP sessions, fetchers, respond, chats, reports, shared platform rules)
- `bot/platform_rules.py` — shared hard filters, profile-fit scoring, and cover-letter selection
- `bot/habr_career.py` — public Habr Career search/detail collector
- `bot/habr_browser.py` — authenticated Habr Career browser/API operations
- `bot/huntee.py` — authenticated Huntee vacancy collector/normalizer
- `bot/huntee_browser.py` — authenticated Huntee browser/API operations
- `run.py` — hh.ru CLI orchestration: `collect` / `respond`
- `config.yaml` — profile, search, limits, filters, platform settings, letter templates
- `out/` — per-run artifacts (approved batches, logs, reports)
- `tools/hh-ru-apply/hh_ru_apply.py` — deterministic hh.ru agent adapter
- `tools/habr-career/habr_career.py` — deterministic Habr Career agent adapter
- `tools/huntee/huntee.py` — deterministic Huntee agent adapter
- `AGENTS.md`, `.agents/skills/`, `knowledge/` — agent harness layers

## Setup

```bash
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium
```

The browser automation attaches to the existing VM Chrome over CDP at `http://localhost:29229`; it does not launch a separate browser profile.

## Habr Career adapter

Safe environment check:

```bash
TOOL_ARGS='{"op":"status"}' python3 tools/habr-career/habr_career.py
```

Public vacancy collection — no login and no applications:

```bash
TOOL_ARGS='{"op":"collect","detail_limit":60}' python3 tools/habr-career/habr_career.py
```

Prepare a deduplicated batch with cover letters — still no applications:

```bash
TOOL_ARGS='{"op":"prepare","max":5}' python3 tools/habr-career/habr_career.py
```

Authenticated audit and applications require the user to be logged in to `career.habr.com` in the VM browser. `respond` is sensitive and refuses to run without `confirm:true` plus an approved batch file. See `knowledge/habr-career-apply/habr-career-apply.md` for the exact contract.

## Huntee adapter

Safe environment check:

```bash
TOOL_ARGS='{"op":"status"}' python3 tools/huntee/huntee.py
```

Huntee vacancy collection requires the user to be logged in to `huntee.ru` in the VM browser; it reads vacancies but does not send applications:

```bash
TOOL_ARGS='{"op":"collect","max_pages":2}' python3 tools/huntee/huntee.py
TOOL_ARGS='{"op":"prepare","max":5}' python3 tools/huntee/huntee.py
```

`respond` is sensitive and refuses to run without `confirm:true` plus an approved batch file. See `knowledge/huntee-apply/huntee-apply.md` for the exact contract.

## Agent harness verification

The harness routes hh.ru requests through `tools/hh-ru-apply/hh_ru_apply.py`, Habr Career requests through `tools/habr-career/habr_career.py`, and Huntee requests through `tools/huntee/huntee.py` instead of ad-hoc scripts. Checks:

1. **Positive/default test** — user phrase «сделай прогон» / «проверь письма» → agent selects the `hh-ru-apply` skill and calls the tool. Command: `TOOL_ARGS='{"op":"status"}' python3 tools/hh-ru-apply/hh_ru_apply.py` → exit 0, JSON with `chrome_cdp`. Pass: valid JSON, no ad-hoc fetching.
2. **Narrow explicit test** — «проверь только письма» runs only the audit: `TOOL_ARGS='{"op":"audit"}' python3 tools/hh-ru-apply/hh_ru_apply.py` → `result.missing` list, no collection or sending. Pass: no `run.py collect`/`respond` in the process list during the run.
3. **Negative argument test** — `TOOL_ARGS='{"op":"bogus"}' python3 tools/hh-ru-apply/hh_ru_apply.py` → `{"error":"invalid arguments: ..."}`, exit code 1. Same for missing input and for `respond` without `confirm:true`.
4. **Failure-path test** — stop Chrome (or point CDP away) and run `status`/`audit` → output contains `chrome_unreachable`/`chrome_error` and exit code 0 (status) or the error surfaced in `result` (audit). Pass: error is explicit in JSON, never masked or silently retried.
5. **Output consistency test** — compare the agent's chat report with the JSON of the same run: vacancy ids/counts in the report must match `results`/`result.missing` exactly, no invented values. Pass: every claimed id appears in the tool output.
6. **Habr positive/public test** — `TOOL_ARGS='{"op":"collect","detail_limit":3,"max_pages":1,"queries":["QA Java"]}' python3 tools/habr-career/habr_career.py` → valid JSON, artifact written, no browser login required and no application endpoints called.
7. **Habr sensitive-guard test** — `TOOL_ARGS='{"op":"respond","approved":"out/habr_career/approved_habr.json","max":1}' python3 tools/habr-career/habr_career.py` → invalid arguments, exit 1, because `confirm:true` is missing.
8. **Huntee unauthenticated failure-path test** — `TOOL_ARGS='{"op":"collect","max_pages":1,"queries":["QA Java"]}' python3 tools/huntee/huntee.py` → valid JSON with explicit `auth_required`, no application endpoints called.
9. **Huntee sensitive-guard test** — `TOOL_ARGS='{"op":"respond","approved":"out/huntee/approved_huntee.json","max":1}' python3 tools/huntee/huntee.py` → invalid arguments, exit 1, because `confirm:true` is missing.

Last self-verified: 2026-12-08 — `run.py --help`; 53 stdlib unit tests; compileall for `bot`, `tools`, and `run.py`; Habr `status` (public site and Chrome CDP reachable); earlier live public Habr `collect` smoke (114 unique, 20 details fetched, 7 approved/13 review/0 skipped, zero errors); authenticated Habr `audit` parser and real `respond` verified on live responses; Huntee `status` (public site and Chrome CDP reachable, login absent); unauthenticated Huntee `collect` failure path returns explicit `auth_required`; hh.ru, Habr, and Huntee invalid-input guards exit 1. Not verified yet: authenticated Huntee `collect`/`audit` schemas and real `respond`, because they require the user's logged-in Huntee account, candidate resume, and explicit application approval.
