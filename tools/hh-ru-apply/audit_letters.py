#!/usr/bin/env python3
"""Audit helper: list hh.ru applications of the last 7 days with hasResponseLetter.

Read-only. Prints JSON to stdout:
{"topics":[{"vacancyId","chatId","creationTime","hasResponseLetter"}], "missing":[vacancyId...]}
On failure prints {"error": "..."} and exits 0 unless Chrome is unreachable (exit 2).
"""
import html
import json
import os
import sys
from datetime import datetime, timedelta

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)


def main():
    try:
        from bot.session import HhSession
    except Exception as e:
        print(json.dumps({"error": f"import failure: {e}"}))
        return 0
    try:
        s = HhSession()
    except Exception as e:
        print(json.dumps({"error": f"chrome_unreachable: {e}"}))
        return 2
    try:
        page = s.page
        page.goto("https://hh.ru/applicant/negotiations", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2000)
        topics = []
        for p in range(8):
            r = page.evaluate(
                """async(p)=>{const r=await fetch('/applicant/negotiations?page='+p,{headers:{'Accept':'text/html'}});const t=await r.text();const m=t.match(/<template[^>]*id="HH-Lux-InitialState">([\\s\\S]*?)<\\/template>/);return m?m[1]:null;}""",
                p,
            )
            if not r:
                break
            try:
                data = json.loads(html.unescape(r))
            except Exception:
                break
            an = data.get("applicantNegotiations") or {}
            tl = an.get("topicList")
            if isinstance(tl, str):
                tl = json.loads(tl)
            if not tl:
                break
            topics.extend(tl)
        now = datetime.now().astimezone()
        cutoff = now - timedelta(days=7)
        fresh = []
        for t in topics:
            ct = str(t.get("creationTime") or "")
            try:
                created = datetime.fromisoformat(ct)
                if created.tzinfo is None:
                    created = created.astimezone()
            except ValueError:
                continue
            if created >= cutoff:
                fresh.append(
                    {
                        "vacancyId": str(t.get("vacancyId") or ""),
                        "chatId": t.get("chatId"),
                        "creationTime": ct,
                        "hasResponseLetter": bool(t.get("hasResponseLetter")),
                    }
                )
        missing = [t["vacancyId"] for t in fresh if not t["hasResponseLetter"]]
        print(json.dumps({"topics": fresh, "missing": missing, "total_fresh": len(fresh)}))
        return 0
    except Exception as e:
        print(json.dumps({"error": f"runtime failure: {e}"}))
        return 0
    finally:
        try:
            s.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
