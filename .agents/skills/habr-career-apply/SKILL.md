---
name: habr-career-apply
description: Habr Career vacancy search and job-application automation through public vacancy pages plus the logged-in Chrome session — use when the user asks to search remote QA vacancies on Habr Career, prepare or send an application batch, audit responses, or extend the multi-platform job-search workflow.
---

# habr-career-apply

## When to use

Triggers: "Хабр Карьера", "Habr Career", "career.habr", requests to search/apply/report on Habr Career vacancies, or multi-platform job-search work that includes this platform.

## Default workflow

1. Run the deterministic adapter in `status` mode:
   `TOOL_ARGS='{"op":"status"}' python3 tools/habr-career/habr_career.py`
2. Run `collect` for public vacancy collection. This does not require login and never sends applications:
   `TOOL_ARGS='{"op":"collect","detail_limit":60}' python3 tools/habr-career/habr_career.py`
3. Review the counts and `top` entries. The collector already applies shared hard filters, profile-fit scoring, and cover-letter selection.
4. Build a deduplicated batch with `prepare` (default maximum 10, use 3–5 for the first live batch):
   `TOOL_ARGS='{"op":"prepare","max":5}' python3 tools/habr-career/habr_career.py`
5. Only if the user explicitly asked for applications and gave/confirmed a count, run `respond` with `confirm:true`. Never use it for a collection-only request.
6. Run `audit` after sends and before preparing later batches. Treat its output as the best available dedupe source, but remember that its parser may need one live-session calibration because `/responses` is authenticated.

## Sensitive operations

- `respond` sends real applications to employers. It requires the user's explicit instruction for this batch and `{"confirm": true}`.
- Start with 3–5 applications on Habr Career. Do not increase the batch size until login, response creation, letter patching, and audit extraction have all been verified live.
- CAPTCHA or anti-bot friction → stop and hand over to the user. Never auto-solve, rotate, or retry-storm.
- Prescreening/choice questions → skip unless the user approved exact answers.
- External application links → skip; they leave the controlled platform flow.

## Boundaries

- Never invent resume facts. Letters come from `config.yaml` and verified profile facts only.
- Stop-companies are absolute: Ростелеком/РТК and subsidiaries, Ак Барс Банк.
- Do not change profile visibility, privacy, notification, or account settings.
- Do not bypass authenticated areas when `auth_required` is returned; ask the user to log in through the browser.

## Reporting

Report in Russian directly in chat: collected/approved/review/skipped counts, prepared ids, sent ids, and blockers. Do not make a file the only deliverable.

## Details

Exact adapter contract and edge cases: `knowledge/habr-career-apply/habr-career-apply.md`.
