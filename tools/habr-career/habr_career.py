#!/usr/bin/env python3
"""Детерминированный адаптер возможности habr-career-apply.

Вход: JSON-объект в TOOL_ARGS или argv[1].
Выход: ровно один JSON-объект в stdout. Некорректный вход завершает работу с кодом 1;
ошибки выполнения возвращаются внутри JSON и не вызывают скрытых повторов.

Операции:
  status   - быстрая read-only проверка публичного сайта, Chrome CDP и артефактов.
  collect  - сбор публичных вакансий и классификация по профилю. Без логина и откликов.
  prepare  - дедуплицированный approved-JSON с письмами. Без отправки откликов.
  audit    - read-only извлечение откликов пользователя через авторизованный Chrome.
  respond  - ЧУВСТВИТЕЛЬНО: реальные отклики. Требует {"confirm": true, "approved": path, "max": N}.
"""
import json
import os
import random
import re
import sys
import time
import urllib.request
from datetime import datetime

import yaml

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from bot.habr_browser import HabrBrowserError, HabrSession, extract_response_entries, extract_response_entries_from_html, merge_response_entry, respond_vacancy
from bot.habr_career import collect_vacancies, embedded_state
from bot.platform_rules import pick_letter, profile_fit

OUT_DIR = os.path.join(REPO_ROOT, "out", "habr_career")
CANDIDATES_PATH = os.path.join(OUT_DIR, "candidates.json")
RESPONDED_IDS_PATH = os.path.join(OUT_DIR, "responded_ids.json")
AUDIT_PATH = os.path.join(OUT_DIR, "audit.json")
VALID_OPS = ("status", "collect", "prepare", "audit", "respond")
MAX_RESPOND = 10


def invalid(msg):
    print(json.dumps({"error": f"invalid arguments: {msg}"}, ensure_ascii=False))
    return 1


def load_args():
    raw = os.environ.get("TOOL_ARGS") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if not raw:
        return None, "no input: pass a JSON object via TOOL_ARGS or argv[1]"
    try:
        args = json.loads(raw)
    except Exception as exc:
        return None, f"not valid JSON: {exc}"
    if not isinstance(args, dict):
        return None, "input must be a JSON object"
    return args, None


def load_config():
    path = os.path.join(REPO_ROOT, "config.yaml")
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def responded_ids():
    data = read_json(RESPONDED_IDS_PATH, [])
    return {str(x) for x in data} if isinstance(data, list) else set()


def save_responded_ids(ids):
    write_json(RESPONDED_IDS_PATH, sorted(str(x) for x in ids))


def op_status():
    out = {"op": "status", "platform": "habr_career", "public_site": False, "chrome_cdp": False, "artifacts": {}}
    try:
        import requests

        response = requests.get(
            "https://career.habr.com/vacancies?q=QA&remote=true",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=8,
        )
        out["public_site"] = response.status_code == 200
        out["public_status"] = response.status_code
    except Exception as exc:
        out["public_error"] = str(exc)
    try:
        with urllib.request.urlopen("http://localhost:29229/json/version", timeout=4) as resp:
            info = json.loads(resp.read().decode())
            out["chrome_cdp"] = True
            out["browser"] = info.get("Browser", "")
    except Exception as exc:
        out["chrome_error"] = f"chrome_unreachable: {exc}"
    for name, path in (
        ("candidates.json", CANDIDATES_PATH),
        ("audit.json", AUDIT_PATH),
        ("responded_ids.json", RESPONDED_IDS_PATH),
    ):
        if os.path.exists(path):
            entry = {"mtime": int(os.path.getmtime(path))}
            data = read_json(path, None)
            if isinstance(data, list):
                entry["entries"] = len(data)
            elif isinstance(data, dict):
                entry["entries"] = len(data.get("approved") or data.get("entries") or [])
            out["artifacts"][name] = entry
    out["config_present"] = os.path.exists(os.path.join(REPO_ROOT, "config.yaml"))
    print(json.dumps(out, ensure_ascii=False))
    return 0


def op_collect(args):
    max_pages = args.get("max_pages")
    if max_pages is not None and (not isinstance(max_pages, int) or not 1 <= max_pages <= 5):
        return "max_pages must be an int in [1, 5]"
    detail_limit = args.get("detail_limit", 60)
    if not isinstance(detail_limit, int) or not 1 <= detail_limit <= 150:
        return "detail_limit must be an int in [1, 150]"
    queries = args.get("queries")
    if queries is not None and (
        not isinstance(queries, list) or not queries or not all(isinstance(q, str) and q.strip() for q in queries)
    ):
        return "queries must be a non-empty array of strings"
    try:
        applied = responded_ids()
        audit = read_json(AUDIT_PATH, {})
        for entry in audit.get("entries") or []:
            if entry.get("vacancyId"):
                applied.add(str(entry["vacancyId"]))
        result = collect_vacancies(
            load_config(),
            max_pages=max_pages,
            queries=queries,
            detail_limit=detail_limit,
            applied_ids=applied,
        )
    except Exception as exc:
        print(json.dumps({"op": "collect", "error": str(exc)}, ensure_ascii=False))
        return None
    write_json(CANDIDATES_PATH, result)
    out = {
        "op": "collect",
        "artifact": os.path.relpath(CANDIDATES_PATH, REPO_ROOT),
        "unique_vacancies": result["unique_vacancies"],
        "details_fetched": result["details_fetched"],
        "approved": len(result["approved"]),
        "review": len(result["review"]),
        "skipped": len(result["skipped"]),
        "errors": {key: len(value) for key, value in result["errors"].items()},
        "top": [
            {
                "id": item["id"],
                "name": item["name"],
                "company": item["company"],
                "score": item["fit"]["score"],
                "url": item["url"],
            }
            for item in result["approved"][:10]
        ],
    }
    print(json.dumps(out, ensure_ascii=False))
    return None


def _candidate_entries(data, include_review=False, include_skipped=False):
    entries = list(data.get("approved") or [])
    if include_review:
        entries.extend(data.get("review") or [])
    if include_skipped:
        entries.extend(data.get("skipped") or [])
    entries.sort(key=lambda x: ((x.get("fit") or {}).get("score", 0), x.get("publicationTimeIso") or ""), reverse=True)
    return entries


def op_prepare(args):
    mx = args.get("max", 10)
    if not isinstance(mx, int) or not 1 <= mx <= MAX_RESPOND:
        return f"max must be an int in [1, {MAX_RESPOND}]"
    source = args.get("source", os.path.relpath(CANDIDATES_PATH, REPO_ROOT))
    source_path = source if os.path.isabs(source) else os.path.join(REPO_ROOT, source)
    if not os.path.isfile(source_path):
        return f"candidates file not found: {source}"
    data = read_json(source_path, None)
    if not isinstance(data, dict):
        return "candidates file must be a JSON object produced by collect"
    ids = args.get("ids")
    if ids is not None and (
        not isinstance(ids, list) or not ids or not all(isinstance(v, (str, int)) and re.fullmatch(r"\d+", str(v)) for v in ids)
    ):
        return "ids must be a non-empty array of numeric vacancy ids"
    wanted_ids = [str(v) for v in ids] if ids is not None else None
    include_review = args.get("include_review") is True or wanted_ids is not None
    done = responded_ids()
    audit = read_json(AUDIT_PATH, {})
    for entry in audit.get("entries") or []:
        if entry.get("vacancyId"):
            done.add(str(entry["vacancyId"]))

    cfg = load_config()
    habr_limits = (((cfg.get("platforms") or {}).get("habr_career") or {}).get("limits") or {})
    max_per_company = int(habr_limits.get("max_per_company") or (cfg.get("limits") or {}).get("max_per_company") or 3)
    company_counts = {}
    prepared = []
    skipped = []
    entries = _candidate_entries(data, include_review=include_review, include_skipped=wanted_ids is not None)
    if wanted_ids is not None:
        positions = {vid: index for index, vid in enumerate(wanted_ids)}
        entries = [item for item in entries if str(item.get("id") or "") in positions]
        entries.sort(key=lambda item: positions[str(item.get("id") or "")])
    for item in entries:
        vid = str(item.get("id") or "")
        if not vid:
            continue
        if vid in done:
            skipped.append({"id": vid, "name": item.get("name"), "reason": "already responded/audited"})
            continue
        company = item.get("company") or ""
        letter = item.get("letter") or ""
        if not letter.strip() and wanted_ids is not None:
            letter = pick_letter(item, cfg)
        if not letter.strip():
            skipped.append({"id": vid, "name": item.get("name"), "reason": "missing letter"})
            continue
        if item.get("externalLink"):
            skipped.append({"id": vid, "name": item.get("name"), "reason": "external application form"})
            continue
        filter_cfg = (cfg.get("filter") or {})
        stop_patterns = filter_cfg.get("stop_company_patterns") or []
        if any(re.search(pattern, company or "", re.IGNORECASE) for pattern in stop_patterns):
            skipped.append({"id": vid, "name": item.get("name"), "company": company, "reason": "stop-company"})
            continue
        excluded = next((ex for ex in (filter_cfg.get("exclude_companies") or []) if ex and ex.lower() in company.lower()), None)
        if excluded:
            skipped.append({"id": vid, "name": item.get("name"), "company": company, "reason": "excluded company"})
            continue
        fit = item.get("fit") or (profile_fit(item) if wanted_ids is not None else None)
        fit_reasons_list = (fit or {}).get("reasons") or []
        if "developer role, not QA" in fit_reasons_list:
            skipped.append({"id": vid, "name": item.get("name"), "company": company, "reason": "developer role, not QA"})
            continue
        fit_reasons = " ".join(fit_reasons_list)
        if wanted_ids is None and "possible non-Java automation stack" in fit_reasons:
            skipped.append({"id": vid, "name": item.get("name"), "reason": "possible non-Java automation stack"})
            continue
        if company_counts.get(company, 0) >= max_per_company:
            skipped.append({"id": vid, "name": item.get("name"), "company": company, "reason": f"company limit {max_per_company}"})
            continue
        company_counts[company] = company_counts.get(company, 0) + 1
        prepared.append(
            {
                "platform": "habr_career",
                "id": vid,
                "name": item.get("name"),
                "company": item.get("company"),
                "url": item.get("url"),
                "letter": letter,
                "fit": item.get("fit") or fit,
            }
        )
        if len(prepared) >= mx:
            break

    output = args.get("output") or os.path.join("out", "habr_career", "approved_habr.json")
    output_path = output if os.path.isabs(output) else os.path.join(REPO_ROOT, output)
    write_json(output_path, prepared)
    print(
        json.dumps(
            {
                "op": "prepare",
                "approved_file": os.path.relpath(output_path, REPO_ROOT),
                "prepared": len(prepared),
                "skipped": skipped,
                "ids": [item["id"] for item in prepared],
            },
            ensure_ascii=False,
        )
    )
    return None


def op_audit():
    out = {"op": "audit", "platform": "habr_career"}
    try:
        session = HabrSession()
    except Exception as exc:
        out["error"] = f"chrome_unreachable: {exc}"
        print(json.dumps(out, ensure_ascii=False))
        return 0
    try:
        logged_in = session.is_logged_in()
        out["logged_in"] = logged_in
        if not logged_in:
            out["error"] = "auth_required: log in to career.habr.com in the VM browser"
            print(json.dumps(out, ensure_ascii=False))
            return 0
        entries_by_id = {}
        pages_fetched = 0
        for page in range(1, 6):
            path = "/responses" if page == 1 else f"/responses?page={page}"
            fetched = session.fetch_html(path)
            out["http_status"] = fetched.get("status")
            if fetched.get("status") in (401, 403) or "auth_required" in (fetched.get("url") or ""):
                out["error"] = "auth_required: responses page redirected to login"
                print(json.dumps(out, ensure_ascii=False))
                return 0
            html = fetched.get("html") or ""
            page_entries = extract_response_entries_from_html(html)
            if page == 1:
                try:
                    page_entries.extend(extract_response_entries(embedded_state(html)))
                except Exception:
                    pass
            new_entries = 0
            for entry in page_entries:
                key = str(entry.get("vacancyId") or "")
                if key and key not in entries_by_id:
                    entries_by_id[key] = dict(entry)
                    new_entries += 1
                elif key:
                    merge_response_entry(entries_by_id[key], entry)
            pages_fetched += 1
            if not page_entries or (page > 1 and new_entries == 0):
                break
        entries = list(entries_by_id.values())
        result = {
            "platform": "habr_career",
            "audited_at": datetime.now().isoformat(timespec="seconds"),
            "entries": entries,
            "missing_letters": [entry["vacancyId"] for entry in entries if entry.get("hasCoverLetter") is False],
        }
        write_json(AUDIT_PATH, result)
        ids = responded_ids()
        ids.update(entry["vacancyId"] for entry in entries if entry.get("vacancyId"))
        save_responded_ids(ids)
        out.update({"entries": len(entries), "pages_fetched": pages_fetched, "missing_letters": result["missing_letters"], "artifact": os.path.relpath(AUDIT_PATH, REPO_ROOT)})
        if not entries:
            out["parser_note"] = "no response entries recognized; schema may need a live-session calibration"
        print(json.dumps(out, ensure_ascii=False))
        return 0
    finally:
        session.close()


def _validate_approved(path):
    approved_path = path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)
    if not os.path.isfile(approved_path):
        return None, f"approved file not found: {path}"
    try:
        data = read_json(approved_path, None)
    except Exception as exc:
        return None, f"approved file is not valid JSON: {exc}"
    if not isinstance(data, list) or not data:
        return None, "approved file must be a non-empty JSON array"
    for item in data:
        if not isinstance(item, dict) or not item.get("id") or not isinstance(item.get("letter"), str) or not item["letter"].strip():
            return None, "each approved entry needs a non-empty string 'letter' and an 'id'"
        if not re.fullmatch(r"\d+", str(item["id"])):
            return None, "approved vacancy id must contain digits only"
    return (approved_path, data), None


def op_respond(args):
    if args.get("confirm") is not True:
        return 'respond is sensitive: pass {"confirm": true} plus approved and max'
    approved_arg = args.get("approved")
    if not approved_arg or not isinstance(approved_arg, str):
        return "missing 'approved' path to the approved-vacancies JSON"
    validated, error = _validate_approved(approved_arg)
    if error:
        return error
    approved_path, items = validated
    mx = args.get("max", 5)
    if not isinstance(mx, int) or not 1 <= mx <= MAX_RESPOND:
        return f"max must be an int in [1, {MAX_RESPOND}]"

    out = {"op": "respond", "platform": "habr_career", "results": [], "sent": 0, "created": 0}
    try:
        session = HabrSession()
    except HabrBrowserError as exc:
        out["error"] = str(exc)
        print(json.dumps(out, ensure_ascii=False))
        return None
    except Exception as exc:
        out["error"] = f"chrome_unreachable: {exc}"
        print(json.dumps(out, ensure_ascii=False))
        return None

    try:
        if not session.is_logged_in():
            out["error"] = "auth_required: log in to career.habr.com in the VM browser"
            print(json.dumps(out, ensure_ascii=False))
            return None
        done = responded_ids()
        cfg = load_config()
        habr_limits = (((cfg.get("platforms") or {}).get("habr_career") or {}).get("limits") or {})
        pause_after = habr_limits.get("pause_between_seconds") or [4, 8]
        consecutive_errors = 0
        for item in items:
            if out["created"] >= mx:
                break
            vid = str(item["id"])
            already_done = vid in done
            if already_done:
                result = {"status": "already", "detail": "local/audit dedupe"}
            else:
                result = respond_vacancy(session, vid, item["letter"])
            row = {
                "vacancyId": vid,
                "title": item.get("name"),
                "company": item.get("company"),
                "result": result.get("status"),
                "detail": result.get("detail"),
            }
            if result.get("responseId"):
                row["responseId"] = result["responseId"]
            out["results"].append(row)
            if result.get("status") in ("ok", "letter_failed", "uncertain"):
                out["created"] += 1
            if result.get("status") == "ok":
                out["sent"] += 1
                done.add(vid)
                save_responded_ids(done)
                consecutive_errors = 0
            elif result.get("status") in ("already", "letter_failed"):
                done.add(vid)
                save_responded_ids(done)
                consecutive_errors = 0
            elif result.get("status") in ("questions_required", "captcha_required", "auth_required", "rate_limited"):
                consecutive_errors += 2
            else:
                consecutive_errors += 1
            if result.get("status") in ("captcha_required", "auth_required", "rate_limited"):
                out["stopped"] = f"{result.get('status')}: batch stopped; retry only after the platform cooldown/user action"
                break
            if not already_done:
                if isinstance(pause_after, (list, tuple)) and len(pause_after) >= 2:
                    time.sleep(random.uniform(float(pause_after[0]), float(pause_after[1])))
                else:
                    time.sleep(float(pause_after))
            if consecutive_errors >= 3:
                out["stopped"] = "three consecutive errors/blocks; anti-bot safety stop"
                break
        artifact = os.path.join(OUT_DIR, f"respond_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        write_json(artifact, {"approved_file": approved_path, **out})
        out["artifact"] = os.path.relpath(artifact, REPO_ROOT)
        print(json.dumps(out, ensure_ascii=False))
        return None
    finally:
        session.close()


def main():
    args, err = load_args()
    if err:
        return invalid(err)
    op = args.get("op")
    if op not in VALID_OPS:
        return invalid(f"'op' must be one of {list(VALID_OPS)}")
    if op == "status":
        return op_status()
    if op == "collect":
        err2 = op_collect(args)
        if err2:
            return invalid(err2)
        return 0
    if op == "prepare":
        err2 = op_prepare(args)
        if err2:
            return invalid(err2)
        return 0
    if op == "audit":
        return op_audit()
    err3 = op_respond(args)
    if err3:
        return invalid(err3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
