# huntee-apply — knowledge reference

Detailed reference for the Huntee adapter. `SKILL.md` is the operating procedure; this document is the exact interface and implementation contract.

## Entry point

Run from the repository root:

```bash
TOOL_ARGS='{"op":"<op>", ...}' python3 tools/huntee/huntee.py
```

Input is a JSON object in `TOOL_ARGS` or `argv[1]`. Output is exactly one JSON object on stdout. Invalid input returns `{"error":"invalid arguments: ..."}` with exit code 1.

## Platform/API facts verified from the frontend bundle

- Huntee is a React/Vite SPA at `https://huntee.ru`.
- The frontend uses same-origin API base `/api`; effective endpoints are `/api/v1/...`.
- Bearer access token is stored in `localStorage.accessToken`; requests also use browser cookies with `credentials: include`.
- Candidate vacancy list: `GET /api/v1/vacancies/candidates/list`.
- Personalized candidate vacancy list: `GET /api/v1/vacancies/candidates/personal` with `resume_id`.
- Vacancy detail: `GET /api/v1/vacancies/candidates/<id>`; external fallback: `/api/v1/vacancies/candidates/external/<id>`.
- Application list: `GET /api/v1/applications`.
- Last application resume: `GET /api/v1/applications/last-resume`.
- Candidate resumes: `GET /api/v1/profiles/candidate/resumes`.
- Create application: `POST /api/v1/applications`.

Search params are comma-separated arrays and include `page`, `page_size`, `search`, `sources`, `experience_from`, `experience_to`, `salary_from`, `salary_currency_code`, `include_without_salary`, `country`, `city`, `work_formats`, `grades`, and `work_types`.

The frontend application payload is:

```json
{
  "vacancy_id": "<vacancy id>",
  "resume_id": "<resume id>",
  "video_response_key": null,
  "match_score": null,
  "cover_letter": "<optional letter>"
}
```

## Operations

### `status` — safe environment check

```bash
TOOL_ARGS='{"op":"status"}' python3 tools/huntee/huntee.py
```

Returns public-site reachability, Chrome CDP availability, whether the current browser session can read `GET /profiles/candidate/me`, and artifact metadata.

### `collect` — authenticated vacancy collection, no applications

```bash
TOOL_ARGS='{"op":"collect","max_pages":2}' python3 tools/huntee/huntee.py
```

Requires a logged-in Huntee candidate account in the VM browser. The collector:

1. Connects to the existing Chrome session over CDP.
2. Calls the same API endpoints used by the Huntee frontend.
3. Searches configured QA queries with `work_formats=remote` by default.
4. Normalizes raw fields such as `job_title`, `work_format`, `salary_value_first`, `tags`, `description`, `requirements`, and `company`.
5. Applies shared rules from `bot/platform_rules.py`: hard stop-filters, deterministic profile-fit scoring, and letter selection.
6. Writes full output to `out/huntee/candidates.json`.

Optional arguments: `max_pages` 1–5, `page_size` 1–100, `detail_limit` 1–150, `queries` string array, `resume_id`. If `resume_id` is passed or configured, the collector uses the personalized endpoint. Detailed reads are prioritized by lightweight profile fit, deprioritize already-applied ids from local/audit dedupe, and use small configured pauses to avoid a burst of API requests.

### `prepare` — create an approved batch, no applications

```bash
TOOL_ARGS='{"op":"prepare","max":5}' python3 tools/huntee/huntee.py
```

Removes ids already present in `responded_ids.json` or the latest audit artifact. Every prepared entry has `id`, `name`, `company`, `url`, `letter`, `fit`, and optional `match_score`; the score is rounded the same way as the production frontend before it is sent back. Huntee's application form limits cover letters to 500 characters, so longer letters are skipped rather than silently truncated. Default output: `out/huntee/approved_huntee.json`.

### `audit` — read authenticated application history

```bash
TOOL_ARGS='{"op":"audit","max_pages":5}' python3 tools/huntee/huntee.py
```

Reads `GET /api/v1/applications` pages, writes `out/huntee/audit.json`, and merges recognized vacancy ids into `responded_ids.json`. This dedupe is mandatory because the user may apply manually in parallel.

### `respond` — SENSITIVE: sends real applications

```bash
TOOL_ARGS='{"op":"respond","confirm":true,"approved":"out/huntee/approved_huntee.json","max":5}' python3 tools/huntee/huntee.py
```

Required:

- `confirm: true` literally;
- `approved`: path to a non-empty JSON array; every entry needs `id` and `letter`;
- `max`: integer 1–10, default 5.

Behavior:

1. Requires a logged-in Huntee candidate account in Chrome.
2. Selects a resume id in this order: explicit/configured `resume_id`, last application resume, first candidate resume.
3. Sends one `POST /api/v1/applications` per vacancy using the frontend payload shape.
4. Writes a per-run artifact under `out/huntee/respond_*.json` and updates `responded_ids.json` for `ok` and `already` outcomes.

Statuses:

- `ok` — application created with cover letter;
- `already` — local/audit dedupe or platform says the application exists;
- `questions_required` — video/screening requirement detected;
- `resume_required` — no candidate resume selected/found;
- `no_form` — the vacancy is missing, external-only, or not accepting applications;
- `captcha_required` — stop and hand over to the user;
- `auth_required` — user must log in;
- `rate_limited` — HTTP 429/platform throttling, stop and cool down;
- `uncertain` — timeout/network failure after the request may have reached Huntee; counted against the confirmed batch limit and reconciled by audit;
- `error` — other API failure.

The adapter stops after three consecutive errors/blocks. It does not solve CAPTCHA, rotate browsers, or retry around anti-bot behavior.

## Shared filtering/profile model

`bot/platform_rules.py` is shared across platforms:

- `hard_filter` — stop-title, stop-company, excluded-company, description and salary filters from `config.yaml`;
- `pick_letter` — existing letter templates;
- `profile_fit` — deterministic QA/Java/API fit assessment;
- `categorize_vacancy` — `approved`, `review`, or `skipped` bucket plus the selected letter.

## Safety constraints

- Never bypass CAPTCHA/anti-bot controls.
- Never change account settings, profile visibility, privacy, notifications, or resume content without explicit user approval.
- Never invent resume facts.
- External application links are out of scope.
- First live batch: 3–5 applications, then audit before increasing volume.

## Not yet live-verified

The exact list/detail/application response schemas were reverse-engineered from the production frontend bundle, but they still need one authenticated live calibration. If a parse or endpoint mismatch appears, inspect the real JSON response once and tighten the adapter; do not bypass it with one-off browser scripts.
