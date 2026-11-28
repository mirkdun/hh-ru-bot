# hh-ru-bot

hh.ru auto-application bot: vacancy search, filtering, personalized cover letters, auto-apply with limits, chat assistant, daily reports.

## Layout

- `bot/` — core modules (CDP session, fetchers, respond, chats, report)
- `run.py` — CLI orchestration: `collect` / `respond`
- `config.yaml` — profile, search, limits, filters, letter templates
- `out/` — per-run artifacts (approved batches, logs, reports)
- `tools/hh-ru-apply/hh_ru_apply.py` — deterministic agent adapter (see harness below)
- `AGENTS.md`, `.agents/skills/hh-ru-apply/`, `knowledge/hh-ru-apply/` — agent harness layers

## Agent harness verification

The harness routes hh.ru requests through `tools/hh-ru-apply/hh_ru_apply.py` instead of ad-hoc scripts. Checks:

1. **Positive/default test** — user phrase «сделай прогон» / «проверь письма» → agent selects the `hh-ru-apply` skill and calls the tool. Command: `TOOL_ARGS='{"op":"status"}' python3 tools/hh-ru-apply/hh_ru_apply.py` → exit 0, JSON with `chrome_cdp`. Pass: valid JSON, no ad-hoc fetching.
2. **Narrow explicit test** — «проверь только письма» runs only the audit: `TOOL_ARGS='{"op":"audit"}' python3 tools/hh-ru-apply/hh_ru_apply.py` → `result.missing` list, no collection or sending. Pass: no `run.py collect`/`respond` in the process list during the run.
3. **Negative argument test** — `TOOL_ARGS='{"op":"bogus"}' python3 tools/hh-ru-apply/hh_ru_apply.py` → `{"error":"invalid arguments: ..."}`, exit code 1. Same for missing input and for `respond` without `confirm:true`.
4. **Failure-path test** — stop Chrome (or point CDP away) and run `status`/`audit` → output contains `chrome_unreachable`/`chrome_error` and exit code 0 (status) or the error surfaced in `result` (audit). Pass: error is explicit in JSON, never masked or silently retried.
5. **Output consistency test** — compare the agent's chat report with the JSON of the same run: vacancy ids/counts in the report must match `results`/`result.missing` exactly, no invented values. Pass: every claimed id appears in the tool output.

Last self-verified: 2026-11-29 — verified live on this VM: tests 1–3 (status/audit JSON valid, invalid inputs exit 1 with documented errors, respond confirm/file/max guards). NOT verified: test 4 failure-path (stopping Chrome would break the live user session — error surfaces by construction, not yet observed) and the full `collect` run inside the harness (20+ min network-heavy; exercised repeatedly in production runs on 2026-11-28).
