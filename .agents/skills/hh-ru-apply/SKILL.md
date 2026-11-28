---
name: hh-ru-apply
description: hh.ru vacancy search and job-application automation through the logged-in Chrome session — use when the user asks to search remote QA vacancies, run an application batch, audit or add cover letters, or report on hh.ru applications.
---

# hh-ru-apply

## When to use

Triggers: "прогон", "отклики", "сделай отклики", "найди вакансии", "проверь письма", any request to search/apply/report on hh.ru vacancies for the user.

## Default workflow (generic request, e.g. "сделай прогон")

1. Run the tool in `collect` mode — never hand-rolled fetch scripts:
   `TOOL_ARGS='{"op":"collect"}' python3 tools/hh-ru-apply/hh_ru_apply.py`
2. Filter candidates per `config.yaml` rules + profile fit (manual QA / Java automation; reject honest mismatches: Python/C#/TS-only stacks, junior, game-native, load-testing-only).
3. Write personalized letters (70–90 words, facts from the resume only, signature with phone) into an approved JSON in `out/`.
4. Ask/confirm the batch limit with the user if not given (default 10), then run `respond` mode — sending applications is a sensitive op and requires the user's explicit go.
5. Report **as text in the chat** (never as the only deliverable file): applications grouped by run, skips with reasons. The authoritative source is the hh.ru negotiations list for the day, which also catches the user's own manual applications.
6. Audit `hasResponseLetter` for every fresh application; add missing letters via the chat (see knowledge doc).

## Sensitive / expensive ops — explicit request only

- `respond` (sends real applications to employers) — only on explicit user instruction with a count.
- Full multi-page vacancy re-collection during daytime hours — throttling risk; prefer reusing `out/candidates.json` if fresh (< 24 h).
- Chat sweeping/answering employer questions — separate skill flow; do not mix into a collect/respond run unless asked.

## Boundaries

- CAPTCHA → hand over to the user (suggest opening the Computer tab), never auto-solve.
- Resume-visibility-changing forms → skip, note in report.
- Stop-companies (Ростелеком/РТК, Ак Барс) — hard skip.
- If the tool errors with `chrome_unreachable`, tell the user the browser session is down instead of working around it.

## Reply style

Brief Russian report in chat: counts, grouped vacancy list, what needs the user's decision (captcha, choice-question forms, relaxed filters). No file-only reports.

## Details

Full command reference, output formats, error taxonomy and edge cases: `knowledge/hh-ru-apply/hh-ru-apply.md`.
