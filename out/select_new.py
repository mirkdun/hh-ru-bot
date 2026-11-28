#!/usr/bin/env python3
"""Отбирает новых (неоткликнутых) кандидатов из candidates.json и ранжирует."""
import json
import os
import re
import sys

sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
from bot import respond as respond_mod

ROOT = "/home/ubuntu/hh_bot"

GOOD = [
    (r"(?i)senior|ведущ|lead|старш|qa\s*(инженер|engineer|lead|специалист)", 3),
    (r"(?i)java", 2),
    (r"(?i)финтех|банк|bank|fintech|плат[её]ж|payment|finance", 2),
    (r"(?i)автоматизац|automation|автотест", 2),
    (r"(?i)api|rest|postman", 1),
    (r"(?i)sql|postgres", 1),
    (r"(?i)qa|тестиров|тестирован|test", 1),
]
BAD = [
    (r"(?i)junior|джуниор|стаж[её]р|intern|начинающ", -5),
    (r"(?i)1c|1с|1С", -3),
    (r"(?i)mobile|мобильн|android|ios|flutter|react native", -2),
    (r"(?i)pentest|пентест|security|безопасност", -2),
    (r"(?i)load|нагрузочн|performance", -2),
    (r"(?i)c\#|\.net|dotnet", -2),
    (r"(?i)python", -1),
    (r"(?i)game|игр|gamedev", -3),
    (r"(?i)data engineer|data scientist|аналитик данных", -3),
]


def score(v):
    text = " ".join(str(v.get(k) or "") for k in ("name", "description", "keySkills"))
    s = 0
    for pat, w in GOOD:
        if re.search(pat, text):
            s += w
    for pat, w in BAD:
        if re.search(pat, text):
            s += w
    return s


def main():
    with open(os.path.join(ROOT, "out", "candidates.json"), encoding="utf-8") as f:
        cand = json.load(f)["candidates"]
    s = HhSession()
    page = s.page
    page.goto("https://hh.ru/applicant/negotiations", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(2500)
    neg_ids, info = respond_mod.get_negotiation_ids(page)
    print("negotiations:", len(neg_ids), info)
    s.close()

    new = []
    for v in cand:
        vid = str(v.get("id"))
        if vid in neg_ids:
            continue
        new.append(v)
    print("new candidates:", len(new), "of", len(cand))

    for v in new:
        v["_score"] = score(v)
    new.sort(key=lambda x: -x["_score"])

    out = []
    for v in new[:60]:
        comp = v.get("compensation") or {}
        sal = ""
        if comp.get("from") or comp.get("to"):
            sal = f"{comp.get('from') or ''}-{comp.get('to') or ''} {comp.get('currency') or ''}"
        out.append({
            "id": v.get("id"),
            "name": v.get("name"),
            "company": v.get("company"),
            "area": v.get("area"),
            "salary": sal,
            "score": v["_score"],
            "exp": v.get("workExperience"),
            "skills": (v.get("keySkills") or [])[:8],
            "url": v.get("url"),
            "desc": (v.get("description") or "")[:600],
        })
    with open(os.path.join(ROOT, "out", "new_candidates.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for o in out[:40]:
        print(o["score"], o["id"], (o["name"] or "")[:45], "|", (o["company"] or "")[:25], "|", o["salary"])


if __name__ == "__main__":
    main()
