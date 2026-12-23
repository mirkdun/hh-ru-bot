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

- Output `result.topics`: applications of the last 7 days from the negotiations `topicList` — `vacancyId`, `chatId`, `creationTime`, `hasResponseLetter`. `result.missing`: vacancyIds without a letter.
- Uses `tools/hh-ru-apply/audit_letters.py`, which drives the browser session. Runtime ~30–90 s.
- `{"error":"chrome_unreachable: ..."}` means the browser session is down — report it, never bypass.

### `respond` — SENSITIVE: sends real applications

```
TOOL_ARGS='{"op":"respond","confirm":true,"approved":"out/approved_run.json","max":10}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

- `confirm` must be literal `true` — the adapter refuses otherwise. Only use when the user explicitly asked for applications with a count.
- `approved`: path to a JSON array; every entry needs at least `id` (vacancy id string) and `letter` (personalized cover letter). `name`/`company` are used for reporting.
- `max`: int in [1, 25], default 10.
- Output `results`: per-vacancy `result` strings — `ok sent` (delivered), `already redirected` (NOT proof of a pre-existing application: quick-response vacancies often create the negotiation at that exact minute and then redirect), `no_form` (quick-response, foreign-warning flow, or form unavailable), `questions_choice` (choice-question form needs a spec — see below). Never treat the bare stdout status as final; verify by `audit` creationTime.
- Runtime: ~30–60 s per vacancy plus anti-bot pauses.

## Error taxonomy

- **Invalid input** → `{"error":"invalid arguments: ..."}`, exit code 1. Nothing was executed.
- **Runtime failure of a sub-operation** → `error` field inside the section, exit code 0. Never retried silently.
- **chrome_unreachable** → browser session down; tell the user, do not improvise.

## Post-respond procedures (mandatory)

1. **Verify sends** in the negotiations list (`audit` op), not just the respond log.
2. **Quick-response vacancies** (`no_form` / `forceQuickResponse` redirect) complete without a letter step — retro-add the letter via the chat: open `https://hh.ru/chat/<chatId>`, click `button[data-qa="chatik-chat-message-applicant-action"]`, fill `textarea[data-qa="text-input"]` (native setter), press Enter. Confirm the button disappears. Foreign-country vacancies first need `button[data-qa="relocation-warning-confirm"]`; on current hh.ru that confirm only closes the warning, so the respond flow must click the visible `vacancy-response-link-top` a second time. The response URL should include `employerId` when the collected candidate has `companyId`.
3. **Choice-question forms** (`questions_choice`): probe the form, build a spec JSON `{"vacancyId","letter","selections":[{"name","pick"}],"text_answers":{...}}` and send with `out/answer_choice.py`. Mirror `*_text` inputs belong to the "Свой вариант" option — do not fill them unless that option is chosen. Answer strictly from resume facts; unknown → the honest negative.
4. **CAPTCHA** (`Пройдите капчу` modal): ask the user to solve it in the Computer tab, then re-check state. Never auto-solve, never retry-loop.
5. **Resume-visibility forms** («Чтобы откликнуться на эту вакансию, поменяйте видимость резюме…»): the warning text alone does not prove a hard block — check `button[data-qa="vacancy-response-submit-popup"]`. ЦФТ-style hard block = disabled submit → skip per rules. X5-style = warning shown but submit enabled; still treat as skip-by-default (rule: form demands visibility change) unless the user explicitly overrides for that vacancy. Never change visibility settings.
6. **Instruction-in-letter forms** (e.g. ATB 140570387): some employers ask to copy numbered answers into the cover letter itself ("пронумерованные вопросы и ответы скопируйте в сопроводительное письмо") plus a radio "да, я понял инструкцию". The instructions are visible only in the response form body text, not in the vacancy description — extract `document.body.innerText` of the vacancy_response page. If any question demands experience the resume does not have (e.g. Appium real-device labs), skip honestly rather than invent.


### `resume_bump` — free resume raise-in-search (NOT paid promotion)

```
TOOL_ARGS='{"op":"resume_bump"}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

- Clicks only `button[data-qa^="resume-update-button"]` («Поднять в поиске») on `/applicant/resumes`; never touches paid promotion services or account settings.
- Success confirmation: card text changes to «Обновлено сегодня…» or a cooldown line «Поднять вручную можно <когда>» appears — hh shows the cooldown only after a successful bump. Cooldown is several hours; a repeated same-day run will find the button disabled/cooldown text already present.

### `chat_scan` — read-only chat analysis (unread/questions/letters)

```
TOOL_ARGS='{"op":"chat_scan"}' python3 tools/hh-ru-apply/hh_ru_apply.py
```

- Fetches chat list and fresh threads through same-origin `page.evaluate(fetch)` inside the logged-in browser, classifies unanswered employer/AI questions, unread chats, and recent missing cover letters.
- Writes the full artifact to `out/chat_scan_live.json`; stdout is one JSON object for the adapter.
- In this macOS environment do not use `context.request` for hh/chatik API reads: it egresses through the system VPN and chatik returns 451. Browser-page fetch uses the dedicated Chrome proxy path.

## macOS local browser session

- Dependencies are in `.venv` (Python 3.12): `playwright==1.65.3`, `PyYAML==6.0.2`.
- Start or repair the dedicated session with `tools/hh-ru-apply/start_macos_session.sh`. It launches:
  - local direct proxy `tools/hh-ru-apply/direct_en0_proxy.py` on `127.0.0.1:29230`, bound only to outbound interface `en0`;
  - separate Chrome profile `~/Library/Application Support/hh-bot-chrome` on CDP `localhost:29229`, with `--remote-allow-origins=http://localhost:29229` and proxy `127.0.0.1:29230`.
- The system VPN and the user's normal Chrome profile are not modified. If hh.ru shows the VPN-check while the VPN is active, do not click “Я не использую VPN” as a workaround; use the user-approved direct routing or ask the user to disconnect VPN.
- The VPN may also rewrite hh.ru DNS to fake `240.0.0.x` addresses. `direct_en0_proxy.py` therefore resolves A records through the LAN resolver `192.168.1.1` and only then binds outbound sockets to `en0`; do not replace this with system DNS resolution, or Chrome fetch calls fail with `Failed to fetch`/connect timeouts.
- Chrome 159 requires the non-default `--user-data-dir` and the CDP origin flag above; without it the browser websocket accepts TCP but CDP calls time out.

## Platform constraints

- api.hh.ru is 403-blocked from the VM's datacenter IP — all hh.ru reads go through same-origin fetch inside the logged-in Chrome tab. Direct `requests`/`curl` to hh.ru API will fail; this is expected, not a bug.
- hh.ru throttles after ~30–45 rapid detail fetches — the collector pauses are load-bearing, do not strip them.
- The user applies manually in parallel. Neither `already redirected` nor `no_form` is final evidence by itself: compare `audit` negotiation `creationTime` with the bot run time. In the 2026-12-22 batch several `already` rows were fresh quick-response applications created by the bot, and one `no_form` row was later confirmed as a real negotiation.

## Profile facts for letters/answers (abridged — config.yaml is canonical)

Владимир Елагин, QA, ~5 years: НИЦ Мосты 2021–2024, Сбербанк 2024 (WAY4/Kafka, senior), Ростелеком 2024-11→now (lead, UAT/CRM/Camunda). Java automation ~2 years commercial. Python/C#/mobile-native/Go — NOT resume skills; answer honestly negative. Тула, MSK, remote only. Salary line: «Ориентируюсь на 175 000 ₽ на руки в месяц и выше (эквивалент ~200 000 ₽ gross), финальная сумма обсуждается». Signature: `С уважением, Владимир Елагин, +7 993 535-82-20, Telegram @mirk44`.
