# habr-career-apply — knowledge reference

Detailed reference for the Habr Career adapter. `SKILL.md` is the operating procedure; this document is the exact interface and implementation contract.

## Entry point

Run from the repository root:

```bash
TOOL_ARGS='{"op":"<op>", ...}' python3 tools/habr-career/habr_career.py
```

Input is a JSON object in `TOOL_ARGS` or `argv[1]`. Output is exactly one JSON object on stdout. Invalid input returns `{"error":"invalid arguments: ..."}` with exit code 1.

## Operations

### `status` — safe environment check

```bash
TOOL_ARGS='{"op":"status"}' python3 tools/habr-career/habr_career.py
```

Returns:

- `public_site` / `public_status` — whether public vacancy search is reachable;
- `chrome_cdp` — whether the VM Chrome CDP endpoint is reachable;
- `artifacts` — mtimes/counts for `out/habr_career/candidates.json`, `audit.json`, and `responded_ids.json`.

No login is required for collection. Login is required only for `audit` and `respond`.

### `collect` — public vacancy collection, no applications

```bash
TOOL_ARGS='{"op":"collect","detail_limit":60,"max_pages":2}' python3 tools/habr-career/habr_career.py
```

Arguments:

- `detail_limit`: integer 1–150, default 60. Limits detail-page reads.
- `max_pages`: integer 1–5, optional. Overrides `config.yaml`.
- `queries`: non-empty string array, optional. Overrides configured Habr Career queries.

Behavior:

1. Searches public Habr Career pages with `remote=true` and `sort=published_at`.
2. Parses the embedded `application/json` state; no browser automation is needed for collection.
3. Fetches vacancy detail pages with conservative pauses.
4. Normalizes vacancies into the same shape used by hh.ru where possible: `id`, `name`, `company`, `description`, `compensation`, `keySkills`, `remoteWork`, `url`.
5. Applies shared rules from `bot/platform_rules.py`: hard stop-filters, deterministic profile-fit scoring, and letter selection.
6. Writes the full result to `out/habr_career/candidates.json`.

Output includes `unique_vacancies`, `details_fetched`, counts for `approved`/`review`/`skipped`, error counts, and up to 10 `top` approved vacancies.

### `prepare` — create an approved batch, no applications

```bash
TOOL_ARGS='{"op":"prepare","max":5}' python3 tools/habr-career/habr_career.py
```

Arguments:

- `max`: integer 1–10, default 10. Use 3–5 for initial live batches.
- `source`: optional candidates JSON path, default `out/habr_career/candidates.json`.
- `output`: optional output path, default `out/habr_career/approved_habr.json`.
- `include_review`: optional boolean. Default false; review vacancies stay out of the automatic batch.

The operation removes ids already present in `responded_ids.json` or the latest audit artifact. Every prepared entry has `id`, `name`, `company`, `url`, `letter`, and `fit`.

### `audit` — read authenticated response history

```bash
TOOL_ARGS='{"op":"audit"}' python3 tools/habr-career/habr_career.py
```

Uses the logged-in Chrome tab on `career.habr.com` and fetches `/responses` same-origin. It writes `out/habr_career/audit.json` and merges recognized vacancy ids into `responded_ids.json`.

Important: `/responses` is authenticated and its exact schema has not yet been calibrated against a live account. `extract_response_entries` is intentionally generic: it recognizes nested `vacancy` objects or flat `vacancyId` fields and treats `message`, `body`, or `messageHtml` as cover-letter evidence. If zero entries are recognized on a real account, inspect the embedded JSON once and tighten the parser instead of bypassing the adapter.

### `respond` — SENSITIVE: sends real applications

```bash
TOOL_ARGS='{"op":"respond","confirm":true,"approved":"out/habr_career/approved_habr.json","max":5}' python3 tools/habr-career/habr_career.py
```

Required:

- `confirm: true` literally;
- `approved`: path to a non-empty JSON array; every entry needs `id` and `letter`;
- `max`: integer 1–10, default 5.

Behavior:

1. Connects to Chrome over CDP and requires `window.app.isUserLoggedIn` on `career.habr.com`.
2. For every vacancy, checks `/api/frontend_v1/vacancies/<id>/responses_strategy`. Explicit prescreening requirements are skipped as `questions_required`.
3. Creates the application through the platform's own frontend endpoint: `POST /api/frontend/vacancies/<id>/responses` with same-origin browser cookies and the page CSRF token.
4. Extracts the created response id and immediately adds the cover letter through `PATCH /api/frontend/vacancies/<id>/responses/<responseId>` with form field `body`.
5. Writes a per-run artifact under `out/habr_career/respond_*.json` and updates `responded_ids.json` for `ok`, `already`, and `letter_failed` outcomes.

Statuses:

- `ok` — response created and cover letter patched;
- `already` — local/audit dedupe or platform says the response exists;
- `questions_required` — prescreening/choice answers required;
- `captcha_required` — stop and hand over to the user;
- `auth_required` — user must log in;
- `letter_failed` — the response was probably created, but adding the letter failed; verify manually before any retry;
- `uncertain` — response creation may have succeeded but the response id was not recognized; never retry automatically.

The adapter stops after three consecutive errors/blocks. It does not solve CAPTCHA, rotate browsers, or retry around anti-bot behavior.

## Shared filtering/profile model

`bot/platform_rules.py` is shared across platforms:

- `hard_filter` — stop-title, stop-company, excluded-company, description and salary filters from `config.yaml`;
- `pick_letter` — existing letter templates;
- `profile_fit` — deterministic QA/Java/API fit assessment;
- `categorize_vacancy` — `approved`, `review`, or `skipped` bucket plus the selected letter.

`run.py` uses the same `hard_filter` as the Habr Career collector, so changing stop-companies or salary rules in `config.yaml` affects both platforms consistently.

## Platform notes verified from public pages

- Public search supports `q`, `page`, `sort=published_at`, and `remote=true`.
- Search and vacancy detail pages embed a JSON state in `script[type="application/json"]`.
- Habr Career separates the initial response and cover-letter enrichment in its UI: create response first, then update the response body. This is why `letter_failed` must be treated as a created application.
- Guest responses require a PDF resume, contacts, and reCAPTCHA. They are outside the automation scope; use a logged-in Habr account instead.

## Safety constraints

- Never bypass CAPTCHA/anti-bot controls.
- Never change account settings or profile visibility.
- Never invent resume facts.
- External application links are out of scope.
- First live batch: 3–5 applications, then audit before increasing volume.
