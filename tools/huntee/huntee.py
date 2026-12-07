#!/usr/bin/env python3
"""Детерминированный адаптер возможности huntee-apply.

Вход: JSON-объект в TOOL_ARGS или argv[1].
Выход: ровно один JSON-объект в stdout. Некорректный вход завершает работу с кодом 1.

Операции:
  status   - быстрая read-only проверка сайта, Chrome CDP, авторизации и артефактов.
  collect  - сбор вакансий через авторизованный API и классификация по профилю.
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

from bot.huntee import collect_vacancies, normalize_application
from bot.huntee_browser import HunteeBrowserError, HunteeSession, choose_resume_id, respond_vacancy

OUT_DIR = os.path.join(REPO_ROOT, "out", "huntee")
CANDIDATES_PATH = os.path.join(OUT_DIR, "candidates.json")
RESPONDED_IDS_PATH = os.path.join(OUT_DIR, "responded_ids.json")
AUDIT_PATH = os.path.join(OUT_DIR, "audit.json")
VALID_OPS = ("status", "collect", "prepare", "audit", "respond")
MAX_RESPOND = 10
MAX_COVER_LETTER_CHARS = 500


def _is_plain_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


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


def huntee_cfg(cfg):
    return ((cfg.get("platforms") or {}).get("huntee") or {})


def _session_or_error(out):
    try:
        return HunteeSession(), None
    except HunteeBrowserError as exc:
        out["error"] = str(exc)
    except Exception as exc:
        out["error"] = f"chrome_unreachable: {exc}"
    return None, out


def op_status():
    out = {"op": "status", "platform": "huntee", "public_site": False, "chrome_cdp": False, "artifacts": {}}
    try:
        import requests

        response = requests.get("https://huntee.ru/", headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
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
    if out["chrome_cdp"]:
        session = None
        try:
            session = HunteeSession()
            out["logged_in"] = session.is_logged_in()
        except Exception as exc:
            out["auth_check_error"] = str(exc)
        finally:
            if session:
                session.close()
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


def _configured_resume_id(cfg, args):
    return args.get("resume_id") or (huntee_cfg(cfg).get("resume_id") or "")


def op_collect(args):
    max_pages = args.get("max_pages")
    if max_pages is not None and (not _is_plain_int(max_pages) or not 1 <= max_pages <= 5):
        return "max_pages must be an int in [1, 5]"
    page_size = args.get("page_size")
    if page_size is not None and (not _is_plain_int(page_size) or not 1 <= page_size <= 100):
        return "page_size must be an int in [1, 100]"
    detail_limit = args.get("detail_limit", 60)
    if not _is_plain_int(detail_limit) or not 1 <= detail_limit <= 150:
        return "detail_limit must be an int in [1, 150]"
    queries = args.get("queries")
    if queries is not None and (
        not isinstance(queries, list) or not queries or not all(isinstance(q, str) and q.strip() for q in queries)
    ):
        return "queries must be a non-empty array of strings"
    cfg = load_config()
    out = {"op": "collect", "platform": "huntee"}
    session, errout = _session_or_error(out)
    if not session:
        print(json.dumps(errout, ensure_ascii=False))
        return None
    try:
        if not session.is_logged_in():
            out["error"] = "auth_required: log in to huntee.ru in the VM browser"
            print(json.dumps(out, ensure_ascii=False))
            return None
        resume_id = _configured_resume_id(cfg, args)
        applied = responded_ids()
        audit = read_json(AUDIT_PATH, {})
        for entry in audit.get("entries") or []:
            if entry.get("vacancyId"):
                applied.add(str(entry["vacancyId"]))
        result = collect_vacancies(
            session,
            cfg,
            max_pages=max_pages,
            queries=queries,
            page_size=page_size,
            resume_id=resume_id,
            detail_limit=detail_limit,
            applied_ids=applied,
        )
    finally:
        session.close()
    write_json(CANDIDATES_PATH, result)
    out = {
        "op": "collect",
        "platform": "huntee",
        "artifact": os.path.relpath(CANDIDATES_PATH, REPO_ROOT),
        "unique_vacancies": result["unique_vacancies"],
        "details_fetched": result["details_fetched"],
        "approved": len(result["approved"]),
        "review": len(result["review"]),
        "skipped": len(result["skipped"]),
        "errors": {key: len(value) if isinstance(value, list) else bool(value) for key, value in result["errors"].items()},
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
    if result["errors"].get("auth"):
        out["error"] = result["errors"]["auth"]
    print(json.dumps(out, ensure_ascii=False))
    return None


def _candidate_entries(data, include_review=False):
    entries = list(data.get("approved") or [])
    if include_review:
        entries.extend(data.get("review") or [])
    entries.sort(key=lambda x: ((x.get("fit") or {}).get("score", 0), x.get("publicationTimeIso") or ""), reverse=True)
    return entries


def op_prepare(args):
    mx = args.get("max", 5)
    if not _is_plain_int(mx) or not 1 <= mx <= MAX_RESPOND:
        return f"max must be an int in [1, {MAX_RESPOND}]"
    source = args.get("source", os.path.relpath(CANDIDATES_PATH, REPO_ROOT))
    source_path = source if os.path.isabs(source) else os.path.join(REPO_ROOT, source)
    if not os.path.isfile(source_path):
        return f"candidates file not found: {source}"
    data = read_json(source_path, None)
    if not isinstance(data, dict):
        return "candidates file must be a JSON object produced by collect"
    include_review = args.get("include_review") is True
    done = responded_ids()
    audit = read_json(AUDIT_PATH, {})
    for entry in audit.get("entries") or []:
        if entry.get("vacancyId"):
            done.add(str(entry["vacancyId"]))

    cfg = load_config()
    limits = (huntee_cfg(cfg).get("limits") or {})
    max_per_company = int(limits.get("max_per_company") or (cfg.get("limits") or {}).get("max_per_company") or 3)
    company_counts = {}
    prepared = []
    skipped = []
    for item in _candidate_entries(data, include_review=include_review):
        vid = str(item.get("id") or "")
        if not vid:
            continue
        if vid in done:
            skipped.append({"id": vid, "name": item.get("name"), "reason": "already responded/audited"})
            continue
        letter = item.get("letter") or ""
        if not letter.strip():
            skipped.append({"id": vid, "name": item.get("name"), "reason": "missing letter"})
            continue
        if len(letter.strip()) > MAX_COVER_LETTER_CHARS:
            skipped.append({"id": vid, "name": item.get("name"), "reason": f"letter exceeds Huntee {MAX_COVER_LETTER_CHARS}-char limit"})
            continue
        company = item.get("company") or ""
        company_key = " ".join(company.lower().split())
        if company_counts.get(company_key, 0) >= max_per_company:
            skipped.append({"id": vid, "name": item.get("name"), "company": company, "reason": f"company limit {max_per_company}"})
            continue
        company_counts[company_key] = company_counts.get(company_key, 0) + 1
        prepared.append(
            {
                "platform": "huntee",
                "id": vid,
                "name": item.get("name"),
                "company": item.get("company"),
                "url": item.get("url"),
                "letter": letter,
                "fit": item.get("fit"),
                "match_score": item.get("matchScore"),
                "resume_id": data.get("resume_id"),
            }
        )
        if len(prepared) >= mx:
            break

    output = args.get("output") or os.path.join("out", "huntee", "approved_huntee.json")
    output_path = output if os.path.isabs(output) else os.path.join(REPO_ROOT, output)
    write_json(output_path, prepared)
    print(
        json.dumps(
            {
                "op": "prepare",
                "platform": "huntee",
                "approved_file": os.path.relpath(output_path, REPO_ROOT),
                "prepared": len(prepared),
                "skipped": skipped,
                "ids": [item["id"] for item in prepared],
            },
            ensure_ascii=False,
        )
    )
    return None


def op_audit(args):
    max_pages_arg = args.get("max_pages")
    if max_pages_arg is not None and (not _is_plain_int(max_pages_arg) or not 1 <= max_pages_arg <= 10):
        return "max_pages must be an int in [1, 10]"
    out = {"op": "audit", "platform": "huntee"}
    session, errout = _session_or_error(out)
    if not session:
        print(json.dumps(errout, ensure_ascii=False))
        return 0
    try:
        if not session.is_logged_in():
            out["error"] = "auth_required: log in to huntee.ru in the VM browser"
            print(json.dumps(out, ensure_ascii=False))
            return 0
        entries = []
        errors = []
        max_pages = max_pages_arg or 5
        for page in range(1, max_pages + 1):
            result = session.api("GET", "/applications", params={"page": page, "page_size": 50})
            if not result.get("ok"):
                errors.append({"page": page, "status": result.get("status")})
                break
            data = result.get("data") or {}
            raw_items = data.get("items") if isinstance(data, dict) else data
            if not isinstance(raw_items, list):
                raw_items = []
            for raw in raw_items:
                entry = normalize_application(raw)
                if entry:
                    entries.append(entry)
            total = int(data.get("total") or 0) if isinstance(data, dict) else len(entries)
            if page * 50 >= total or not raw_items:
                break
        result = {
            "platform": "huntee",
            "audited_at": datetime.now().isoformat(timespec="seconds"),
            "entries": entries,
            "missing_letters": [entry["vacancyId"] for entry in entries if not entry.get("hasCoverLetter")],
            "errors": errors,
        }
        write_json(AUDIT_PATH, result)
        ids = responded_ids()
        ids.update(entry["vacancyId"] for entry in entries if entry.get("vacancyId"))
        save_responded_ids(ids)
        out.update({"entries": len(entries), "missing_letters": result["missing_letters"], "artifact": os.path.relpath(AUDIT_PATH, REPO_ROOT)})
        if errors:
            out["errors"] = errors
        print(json.dumps(out, ensure_ascii=False))
        return 0
    finally:
        session.close()


def _match_score_for_resume(item, resume_id):
    """Возвращает match_score только если он рассчитан для того же резюме."""
    prepared_resume_id = item.get("resume_id")
    if prepared_resume_id and str(prepared_resume_id) == str(resume_id):
        return item.get("match_score")
    return None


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
        if len(item["letter"].strip()) > MAX_COVER_LETTER_CHARS:
            return None, f"letters must fit the Huntee {MAX_COVER_LETTER_CHARS}-char limit"
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(item["id"])):
            return None, "approved vacancy id must contain only letters, digits, '-' or '_'"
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
    if not _is_plain_int(mx) or not 1 <= mx <= MAX_RESPOND:
        return f"max must be an int in [1, {MAX_RESPOND}]"

    out = {"op": "respond", "platform": "huntee", "results": [], "sent": 0, "created": 0}
    session, errout = _session_or_error(out)
    if not session:
        print(json.dumps(errout, ensure_ascii=False))
        return None
    try:
        if not session.is_logged_in():
            out["error"] = "auth_required: log in to huntee.ru in the VM browser"
            print(json.dumps(out, ensure_ascii=False))
            return None
        cfg = load_config()
        resume_id, resume_info = choose_resume_id(session, _configured_resume_id(cfg, args))
        out["resume"] = {"id": resume_id, **resume_info}
        if not resume_id:
            out["error"] = "resume_required: create/select a candidate resume in Huntee before responding"
            print(json.dumps(out, ensure_ascii=False))
            return None
        done = responded_ids()
        limits = (huntee_cfg(cfg).get("limits") or {})
        pause_after = limits.get("pause_between_seconds") or [4, 8]
        consecutive_errors = 0
        for item in items:
            if out["created"] >= mx:
                break
            vid = str(item["id"])
            already_done = vid in done
            if already_done:
                result = {"status": "already", "detail": "local/audit dedupe"}
            else:
                match_score = _match_score_for_resume(item, resume_id)
                result = respond_vacancy(session, vid, item["letter"], resume_id, match_score=match_score)
            row = {
                "vacancyId": vid,
                "title": item.get("name"),
                "company": item.get("company"),
                "result": result.get("status"),
                "detail": result.get("detail"),
            }
            if result.get("applicationId"):
                row["applicationId"] = result["applicationId"]
            out["results"].append(row)
            if result.get("status") in ("ok", "uncertain"):
                out["created"] += 1
            if result.get("status") == "ok":
                out["sent"] += 1
                done.add(vid)
                save_responded_ids(done)
                consecutive_errors = 0
            elif result.get("status") == "already":
                done.add(vid)
                save_responded_ids(done)
                consecutive_errors = 0
            elif result.get("status") in ("questions_required", "captcha_required", "auth_required", "resume_required", "rate_limited"):
                consecutive_errors += 2
            else:
                consecutive_errors += 1
            if result.get("status") in ("captcha_required", "auth_required", "resume_required", "rate_limited"):
                out["stopped"] = f"{result.get('status')}: batch stopped; user action or cooldown required"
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
        err2 = op_audit(args)
        if err2:
            return invalid(err2)
        return 0
    err3 = op_respond(args)
    if err3:
        return invalid(err3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
