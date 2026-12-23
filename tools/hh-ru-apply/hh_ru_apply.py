#!/usr/bin/env python3
"""Deterministic adapter for the hh-ru-apply capability.

Input:  JSON object in env TOOL_ARGS or argv[1].
Output: JSON object on stdout. Invalid input -> {"error": "invalid arguments: ..."}, exit 1.
        A failing sub-operation -> "error" inside its section, exit 0 (unless the whole op is impossible).

Ops:
  status   - read-only environment check (Chrome CDP reachability, repo artifacts). Fast, safe.
  collect  - vacancy collection run (read-only on hh.ru; network-heavy, minutes). No applications sent.
  audit    - cover-letter audit of fresh applications via the browser session (read-only).
  chat_scan - read-only scan of hh.ru chats: unread, unanswered questions, recent missing letters.
  respond  - SENSITIVE: sends real applications. Requires {"confirm": true, "approved": "<path>", "max": N}.
  resume_bump - free "raise in search" click on the user resume (NOT paid promotion).
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "out")
VALID_OPS = ("status", "collect", "audit", "chat_scan", "respond", "fix_letters", "resume_bump")
MAX_RESPOND = 25


def invalid(msg):
    print(json.dumps({"error": f"invalid arguments: {msg}"}))
    return 1


def load_args():
    raw = os.environ.get("TOOL_ARGS") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if not raw:
        return None, "no input: pass a JSON object via TOOL_ARGS or argv[1]"
    try:
        args = json.loads(raw)
    except Exception as e:
        return None, f"not valid JSON: {e}"
    if not isinstance(args, dict):
        return None, "input must be a JSON object"
    return args, None


def op_status():
    out = {"op": "status", "chrome_cdp": False, "artifacts": {}}
    try:
        with urllib.request.urlopen("http://localhost:29229/json/version", timeout=5) as r:
            info = json.loads(r.read().decode())
            out["chrome_cdp"] = True
            out["browser"] = info.get("Browser", "")
    except Exception as e:
        out["chrome_error"] = f"chrome_unreachable: {e}"
    for name in ("candidates.json", "new_candidates.json"):
        p = os.path.join(OUT_DIR, name)
        if os.path.exists(p):
            try:
                data = json.load(open(p, encoding="utf-8"))
                n = len(data.get("candidates", data)) if isinstance(data, (dict, list)) else 0
                out["artifacts"][name] = {"entries": n, "mtime": int(os.path.getmtime(p))}
            except Exception:
                out["artifacts"][name] = {"entries": None, "mtime": int(os.path.getmtime(p))}
    out["config_present"] = os.path.exists(os.path.join(REPO_ROOT, "config.yaml"))
    print(json.dumps(out, ensure_ascii=False))
    return 0


def python_bin():
    venv_python = os.path.join(REPO_ROOT, ".venv", "bin", "python")
    return venv_python if os.path.exists(venv_python) else sys.executable


def run_subprocess(cmd, timeout, tail=3000):
    try:
        proc = subprocess.run(
            cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=timeout
        )
        return {"exit_code": proc.returncode, "stdout_tail": proc.stdout[-tail:], "stderr_tail": proc.stderr[-1500:]}
    except subprocess.TimeoutExpired:
        return {"error": f"timeout after {timeout}s"}
    except Exception as e:
        return {"error": f"runtime failure: {e}"}


def op_collect(args):
    timeout = args.get("timeout", 1800)
    if not isinstance(timeout, int) or not 60 <= timeout <= 3600:
        return "timeout must be an int in [60, 3600]"
    res = run_subprocess([python_bin(), "run.py", "collect"], timeout)
    out = {"op": "collect", "run": res}
    cp = os.path.join(OUT_DIR, "candidates.json")
    if os.path.exists(cp):
        try:
            data = json.load(open(cp, encoding="utf-8"))
            out["candidates"] = len(data.get("candidates", []))
        except Exception as e:
            out["candidates_error"] = str(e)
    print(json.dumps(out, ensure_ascii=False))
    return None


def op_audit():
    res = run_subprocess(
        [python_bin(), os.path.join("tools", "hh-ru-apply", "audit_letters.py")], 300, tail=200000
    )
    out = {"op": "audit"}
    tail = res.get("stdout_tail", "")
    line = tail.strip().splitlines()[-1] if tail.strip() else ""
    try:
        out["result"] = json.loads(line)
    except Exception:
        out["run"] = res
    print(json.dumps(out, ensure_ascii=False))
    return 0


def op_chat_scan():
    res = run_subprocess(
        [python_bin(), os.path.join("tools", "hh-ru-apply", "chat_scan.py")], 420, tail=200000
    )
    out = {"op": "chat_scan"}
    tail = res.get("stdout_tail", "")
    line = tail.strip().splitlines()[-1] if tail.strip() else ""
    try:
        out["result"] = json.loads(line)
    except Exception:
        out["run"] = res
    print(json.dumps(out, ensure_ascii=False))
    return 0


def op_resume_bump():
    res = run_subprocess(
        [python_bin(), os.path.join("tools", "hh-ru-apply", "resume_bump.py")], 120, tail=200000
    )
    out = {"op": "resume_bump"}
    tail = res.get("stdout_tail", "")
    line = tail.strip().splitlines()[-1] if tail.strip() else ""
    try:
        out["result"] = json.loads(line)
    except Exception:
        out["run"] = res
    print(json.dumps(out, ensure_ascii=False))
    return 0


def op_fix_letters(args):
    spec = args.get("spec")
    if not spec or not isinstance(spec, str):
        return "missing 'spec' path to the fix-letters JSON"
    ap = spec if os.path.isabs(spec) else os.path.join(REPO_ROOT, spec)
    if not os.path.isfile(ap):
        return f"spec file not found: {spec}"
    res = run_subprocess(
        [python_bin(), os.path.join("tools", "hh-ru-apply", "fix_letters.py"), ap], 900, tail=200000
    )
    out = {"op": "fix_letters"}
    lines = [x for x in res.get("stdout_tail", "").splitlines() if x.strip()]
    rows = []
    final = None
    for line in lines:
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if isinstance(obj, dict) and "results" in obj:
            final = obj
        elif isinstance(obj, dict):
            rows.append(obj)
    if final is not None:
        out["result"] = final
    else:
        out["result"] = {"results": rows, "sent": sum(1 for r in rows if r.get("status") == "ok")}
    if "error" in res:
        out["error"] = res["error"]
    elif res.get("exit_code") not in (0, None):
        out["run_error"] = res.get("stderr_tail", "")[-500:]
    print(json.dumps(out, ensure_ascii=False))
    return 0


def op_respond(args):
    if args.get("confirm") is not True:
        return 'respond is sensitive: pass {"confirm": true} plus approved and max'
    approved = args.get("approved")
    if not approved or not isinstance(approved, str):
        return "missing 'approved' path to the approved-vacancies JSON"
    ap = approved if os.path.isabs(approved) else os.path.join(REPO_ROOT, approved)
    if not os.path.isfile(ap):
        return f"approved file not found: {approved}"
    if os.path.realpath(ap).startswith(os.path.realpath(os.sep)) is False:
        return "bad path"
    try:
        data = json.load(open(ap, encoding="utf-8"))
        if not isinstance(data, list) or not data:
            return "approved file must be a non-empty JSON array"
        for item in data:
            if not isinstance(item, dict) or not item.get("id") or not item.get("letter"):
                return "each approved entry needs at least 'id' and 'letter'"
    except json.JSONDecodeError as e:
        return f"approved file is not valid JSON: {e}"
    mx = args.get("max", 10)
    if not isinstance(mx, int) or not 1 <= mx <= MAX_RESPOND:
        return f"max must be an int in [1, {MAX_RESPOND}]"
    timeout = args.get("timeout", 3600)
    res = run_subprocess(
        [python_bin(), "run.py", "respond", "--approved", ap, "--max", str(mx)], timeout
    )
    results = []
    for line in res.get("stdout_tail", "").splitlines():
        m = re.match(r"\[\d+/\d+\] (\d{7,10}) (.+?) -> (.+)", line)
        if m:
            results.append({"vacancyId": m.group(1), "title": m.group(2).strip(), "result": m.group(3).strip()})
    out = {"op": "respond", "results": results, "sent": sum(1 for r in results if r["result"].startswith("ok"))}
    if "error" in res:
        out["error"] = res["error"]
    elif res.get("exit_code") not in (0, None):
        out["run_error"] = res.get("stderr_tail", "")[-500:]
    print(json.dumps(out, ensure_ascii=False))
    return None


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
    if op == "audit":
        return op_audit()
    if op == "chat_scan":
        return op_chat_scan()
    if op == "resume_bump":
        return op_resume_bump()
    if op == "fix_letters":
        err2 = op_fix_letters(args)
        if err2:
            return invalid(err2)
        return 0
    err3 = op_respond(args)
    if err3:
        return invalid(err3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
