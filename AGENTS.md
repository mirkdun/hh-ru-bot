# AGENTS.md — hh-ru-bot behavior boundaries

## When the capability applies

Use the `hh-ru-apply` skill whenever the user asks to: search hh.ru vacancies, run an application batch ("прогон", "отклики"), check or add cover letters, answer employer chats, or produce application reports.

## Mandatory rules

- **Use the provided tool/skill flow, never ad-hoc commands.** Do not hand-write one-off Playwright/fetch scripts when `tools/hh-ru-apply/hh_ru_apply.py` or the documented `run.py` flow covers the operation. Extend the tool instead of bypassing it.
- **Never bypass anti-bot protection.** CAPTCHAs are solved by the user manually — hand over and wait; never auto-fill, retry-storm, or rotate anything to evade them.
- **Raise the user's resume in hh.ru search before every application batch** ("прогон") using the standard hh.ru "поднять резюме" action when it is already available. Do not buy paid promotion or change account settings to enable it; if boosting is unavailable, note it in the batch report.
- **Never change the user's hh.ru account settings** (resume visibility, searchability, notifications). If a vacancy form demands it, skip the vacancy and note it in the report.
- **Stop-companies are absolute**: Ростелеком, РТК/RTK and subsidiaries, Ак Барс Банк — never apply, no exceptions without an explicit user override for that specific vacancy.
- **Never invent resume facts.** Letters and chat answers use only verified facts from the resume (see `config.yaml` and knowledge doc).

## Sensitive operations — explicit user request only

- `respond` (sending real applications) runs ONLY when the user explicitly asked for applications in this session, with the confirmed count limit (default 10 per batch).
- Retro-adding cover letters to existing chats only for recent applications (current + previous day) unless the user asks otherwise.
- No background/scheduled sweeping unless the user asks for it.

## Out of scope for the default flow

- Applying to vacancies requiring Python/C#/TypeScript/mobile-native game testing stacks (honest profile mismatch) unless the user relaxes the filter.
- Solving employer screening tests with many choice questions automatically — answer only when the spec is reviewed.
- ГНИВЦ vacancy 139544165 — user said skip.
