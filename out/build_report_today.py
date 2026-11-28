#!/usr/bin/env python3
"""Консолидированный Excel-отчёт за 2026-11-20 (все отправленные отклики дня)."""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot import report as report_mod

ROOT = "/home/ubuntu/hh_bot"
OUT = os.path.join(ROOT, "out")

APPLIED_IDS = ["139670478", "139686772", "138440212", "138595925"]
SKIPPED = [
    ("139442497", "no_form: форма отклика недоступна (редирект на вакансию)"),
    ("139199206", "no_form: форма отклика недоступна"),
    ("139363613", "already: уже есть отклик"),
    ("139325394", "already: уже есть отклик"),
    ("139504612", "already: уже есть отклик"),
    ("139466552", "already: уже есть отклик"),
    ("137578424", "questions_choice: 50 вопросов-выбор (большой скрининг-тест) — пропущено"),
    ("138604608", "already: уже есть отклик"),
    ("139481674", "no_form: форма отклика недоступна"),
]


def main():
    cand = {str(v["id"]): v for v in json.load(open(os.path.join(OUT, "candidates.json"), encoding="utf-8"))["candidates"]}
    letters = {str(x["id"]): x.get("letter", "") for x in json.load(open(os.path.join(OUT, "approved_run2.json"), encoding="utf-8"))}
    applied = []
    for vid in APPLIED_IDS:
        v = cand.get(vid)
        if not v:
            continue
        item = dict(v)
        item["letter"] = letters.get(vid, "")
        applied.append(item)
    skipped = []
    for vid, reason in SKIPPED:
        v = cand.get(vid) or {}
        skipped.append({"name": v.get("name"), "company": v.get("company"), "area": v.get("area"),
                        "compensation": v.get("compensation"), "url": v.get("url"), "reason": reason})
    meta = {
        "Дата": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Откликов отправлено": len(applied),
        "Лимит": 10,
        "Примечание": "Свежий прогон: сильные совпадения в основном уже покрыты вчерашним прогоном; часть вакансий с формами-скринингами (50 вопросов) пропущена.",
    }
    path = report_mod.report_path(OUT, "Владимир_Елагин")
    report_mod.write_report(path, applied, skipped, meta)
    print("report:", path, "applied:", len(applied), "skipped:", len(skipped))
    for a in applied:
        print(" -", a["id"], a.get("name"), "|", a.get("company"))


if __name__ == "__main__":
    main()
