#!/usr/bin/env python3
"""Excel-отчёт по свежему прогону 2026-11-22 (лимит 10)."""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot import report as report_mod

ROOT = "/home/ubuntu/hh_bot"
OUT = os.path.join(ROOT, "out")

APPLIED_IDS = ["138749333", "139530803", "138440441", "137872052"]
SKIPPED = [
    ("139442497", "no_form: форма отклика недоступна (редирект на вакансию)"),
    ("139199206", "no_form: форма отклика недоступна (редирект на вакансию)"),
    ("137611662", "settings_prompt: форма просит изменить видимость резюме — по правилам не меняем, пропускаем"),
    ("139630829", "already: уже есть отклик"),
    ("139201204", "already: уже есть отклик"),
    ("139527417", "already: уже есть отклик"),
]


def main():
    cand = {str(v["id"]): v for v in json.load(open(os.path.join(OUT, "candidates.json"), encoding="utf-8"))["candidates"]}
    letters = {str(x["id"]): x.get("letter", "") for x in json.load(open(os.path.join(OUT, "approved_run3.json"), encoding="utf-8"))}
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
        "Примечание": "Свежий прогон за 7 дней: 3 отклика ушли автоматически, 1 (Альфа-Банк QA Fullstack) — вручную с ответами на 2 вопроса-выбора и 4 текстовых вопроса. 137611662 пропущена: форма просит изменить видимость резюме.",
    }
    path = report_mod.report_path(OUT, "Владимир_Елагин")
    report_mod.write_report(path, applied, skipped, meta)
    print("report:", path, "applied:", len(applied), "skipped:", len(skipped))
    for a in applied:
        print(" -", a["id"], a.get("name"), "|", a.get("company"))


if __name__ == "__main__":
    main()
