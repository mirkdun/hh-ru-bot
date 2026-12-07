---
name: huntee-apply
description: Huntee vacancy search and job-application automation through the logged-in Chrome session — use when the user asks to search remote QA vacancies on Huntee, prepare or send an application batch, audit responses, or extend the multi-platform job-search workflow.
---

# huntee-apply

## When to use

Triggers: "Ханти", "Huntee", "huntee.ru", requests to search/apply/report on Huntee vacancies, or multi-platform job-search work that includes this platform.

## Default workflow

1. Run the deterministic adapter in `status` mode:
   `TOOL_ARGS='{"op":"status"}' python3 tools/huntee/huntee.py`
2. Huntee vacancy search is authenticated. If `logged_in` is false or `auth_required` appears, ask the user to log in or register in the VM browser; do not try to bypass that boundary.
3. Run `collect` after login. This reads vacancies but never sends applications:
   `TOOL_ARGS='{"op":"collect","max_pages":2}' python3 tools/huntee/huntee.py`
4. Review the counts and `top` entries. The collector applies shared hard filters, profile-fit scoring, and cover-letter selection.
5. Build a deduplicated batch with `prepare` (use 3–5 for the first live batch):
   `TOOL_ARGS='{"op":"prepare","max":5}' python3 tools/huntee/huntee.py`
6. Only if the user explicitly asked for applications and gave/confirmed a count, run `respond` with `confirm:true`. Never use it for a collection-only request.
7. Run `audit` after sends and before preparing later batches. Treat it as the primary dedupe source because the user may also apply manually.

## Sensitive operations

- `respond` sends real applications to employers. It requires the user's explicit instruction for this batch and `{"confirm": true}`.
- Start with 3–5 applications on Huntee. Do not increase the batch size until login, resume selection, application creation, and audit extraction have all been verified live.
- CAPTCHA or anti-bot friction → stop and hand over to the user. Never auto-solve, rotate, or retry-storm.
- Video/screening requirements → skip unless the user approved exact answers/materials.
- External application links → skip; they leave the controlled platform flow.
- Huntee cover letters are limited to 500 characters; never silently truncate a letter to fit.

## Boundaries

- Never invent resume facts. Letters come from `config.yaml` and verified profile facts only.
- Stop-companies are absolute: Ростелеком/РТК and subsidiaries, Ак Барс Банк.
- Do not change profile visibility, privacy, notification, or account settings.
- Do not create or edit the candidate resume/profile automatically unless the user explicitly asks for that setup step and reviews the facts.

## Reporting

Report in Russian directly in chat: collected/approved/review/skipped counts, prepared ids, sent ids, and blockers. Do not make a file the only deliverable.

## Details

Exact adapter contract and edge cases: `knowledge/huntee-apply/huntee-apply.md`.
