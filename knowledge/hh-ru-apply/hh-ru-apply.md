# hh-ru-apply — knowledge reference

Detailed reference for the hh-ru-apply capability. The SKILL.md is the selection procedure; this document is the exact interface.

## Entry point

All operations go through the deterministic adapter, run from the repo root:

```
TOOL_ARGS='{"op":"<op>", ...}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

Input: a JSON object in the `TOOL_ARGS` environment variable or as `argv[1]`.
Output: exactly one JSON object on stdout. Nothing else is printed by the adapter itself.

## Operations

### `status` — read-only environment check (default safe op)

```
TOOL_ARGS='{"op":"status"}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

Returns: `chrome_cdp` (bool — Chrome with the logged-in hh.ru session reachable at CDP `http://localhost:29229`), `browser` version, `artifacts` (counts/mtimes of `out/candidates.json` etc.), `config_present`.
No arguments. Runtime: < 6 s. Use before anything else; if `chrome_cdp` is false, stop and tell the user the browser session is down — do not attempt workarounds.

### `collect` — vacancy collection (read-only on hh.ru, network-heavy)

```
TOOL_ARGS='{"op":"collect","timeout":1800}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

- `timeout` optional, int seconds, range [60, 3600], default 1800.
- Runs `run.py collect` using `config.yaml`: search queries × 2 pages, 7-day period, remote-only, then per-vacancy detail fetches with anti-throttling pauses. Takes 5–20 minutes.
- Output field `candidates`: count written to `out/candidates.json`; `run.stdout_tail` carries the log tail.
- Throttling symptom: repeated empty payloads in the log — stop the run, reuse the last good `candidates.json` if it is < 24 h old.

### `audit` — cover-letter audit (read-only, needs browser session)

```
TOOL_ARGS='{"op":"audit"}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

- Output `result.topics`: applications of the last 2 days from the negotiations `topicList` — `vacancyId`, `chatId`, `creationTime`, `hasResponseLetter`. `result.missing`: vacancyIds without a letter.
- Uses `tools/hh-ru-apply/audit_letters.py`, which drives the browser session. Runtime ~30–90 s.
- `{"error":"chrome_unreachable: ..."}` means the browser session is down — report it, never bypass.

### `respond` — SENSITIVE: sends real applications

```
TOOL_ARGS='{"op":"respond","confirm":true,"approved":"out/approved_run.json","max":10}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

- `confirm` must be literal `true` — the adapter refuses otherwise. Only use when the user explicitly asked for applications with a count.
- `approved`: path to a JSON array; every entry needs at least `id` (vacancy id string) and `letter` (personalized cover letter). `name`/`company` are used for reporting.
- `max`: int in [1, 25], default 10.
- Output `results`: per-vacancy `result` strings — `ok sent` (delivered), `already redirected` (application exists — often the user's own manual one, verify before retrying), `no_form` (quick-response or form unavailable), `questions_choice` (choice-question form needs a spec — see below).
- Runtime: ~30–60 s per vacancy plus anti-bot pauses.

## Error taxonomy

- **Invalid input** → `{"error":"invalid arguments: ..."}`, exit code 1. Nothing was executed.
- **Runtime failure of a sub-operation** → `error` field inside the section, exit code 0. Never retried silently.
- **chrome_unreachable** → browser session down; tell the user, do not improvise.

## Post-respond procedures (mandatory)

1. **Verify sends** in the negotiations list (`audit` op), not just the respond log.
2. **Quick-response vacancies** (`no_form` / `forceQuickResponse` redirect) complete without a letter step — retro-add the letter via the chat: open `https://hh.ru/chat/<chatId>`, click `button[data-qa="chatik-chat-message-applicant-action"]`, fill `textarea[data-qa="text-input"]` (native setter), press Enter. Confirm the button disappears. Foreign-country vacancies first need `button[data-qa="relocation-warning-confirm"]`.
3. **Choice-question forms** (`questions_choice`): probe the form, build a spec JSON `{"vacancyId","letter","selections":[{"name","pick"}],"text_answers":{...}}` and send with `out/answer_choice.py`. Mirror `*_text` inputs belong to the "Свой вариант" option — do not fill them unless that option is chosen. Answer strictly from resume facts; unknown → the honest negative.
4. **CAPTCHA** (`Пройдите капчу` modal): ask the user to solve it in the Computer tab, then re-check state. Never auto-solve, never retry-loop.

## Platform constraints

- api.hh.ru is 403-blocked from the VM's datacenter IP — all hh.ru reads go through same-origin fetch inside the logged-in Chrome tab. Direct `requests`/`curl` to hh.ru API will fail; this is expected, not a bug.
- hh.ru throttles after ~30–45 rapid detail fetches — the collector pauses are load-bearing, do not strip them.
- The user applies manually in parallel. `already redirected` is usually genuine — verify via negotiations before treating it as a bot error.

## Profile facts for letters/answers (abridged — config.yaml is canonical)

Владимир Елагин, QA, ~5 years: НИЦ Мосты 2021–2024, Сбербанк 2024 (WAY4/Kafka, senior), Ростелеком 2024-11→now (lead, UAT/CRM/Camunda). Java automation ~2 years commercial. Python/C#/mobile-native/Go — NOT resume skills; answer honestly negative. Тула, MSK, remote only. Salary line: «Ориентируюсь на 175 000 ₽ на руки в месяц и выше (эквивалент ~200 000 ₽ gross), финальная сумма обсуждается». Signature: `С уважением, Владимир Елагин, +7 993 535-82-20, Telegram @mirk44`.
