#!/usr/bin/env python3
"""Собирает Excel-отчёт по отправленным за свежий прогон откликам."""
import json
import os
import sys
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot import report as report_mod

ROOT = "/home/ubuntu/hh_bot"
OUT = os.path.join(ROOT, "out")

SENT_IDS = ["139572429", "139485324", "138879304", "139549256", "138704092"]

MORIZO_LETTER = ("Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Автотесты на Java: "
                 "Selenide, Selenium, JUnit, REST Assured; API (REST, Postman, Swagger), SQL/PostgreSQL, Kafka, "
                 "Jenkins, Jira. Есть опыт ручного тестирования и полного цикла: функциональное, регрессионное, "
                 "интеграционное. В Сбербанке тестировал банковские сервисы (проект для крупного банка — мой профиль), "
                 "в Ростелекоме — продуктовые команды. Финтех и e-commerce — сильные домены. Буду рад проекту Morizo. "
                 "С уважением, Владимир Елагин, +7 993 535-82-20")

SKIPPED = [
    ("Тестировщик Fullstack Java", "Бэлл Интегратор", "форма отклика недоступна (no_form)"),
    ("QA-инженер fullstack (Java)", "Национальная Лотерея", "уже есть отклик"),
    ("Senior QA Engineer (back)", "iFuture", "уже есть отклик"),
    ("Senior QA engineer (fullstack)", "iFuture", "уже есть отклик"),
    ("QA Engineer", "Точка Роста", "форма отклика недоступна (no_form)"),
    ("Руководитель тестирования / QA Lead", "Медиагруппа РИМ", "уже есть отклик"),
    ("QA Engineer (гипервизор/Linux)", "БАЗИС", "форма отклика недоступна (no_form)"),
    ("Руководитель направления тестирования", "Норд Клан", "уже есть отклик"),
    ("Инженер по автоматизации (ISPsystem)", "ГК Астра", "вопросы-выбор (radio/checkbox)"),
    ("Специалист по ручному тестированию", "ГНИВЦ", "уже есть отклик"),
    ("QA инженер (automation)", "БАЗИС", "уже есть отклик"),
    ("Automation QA Middle Engineer", "Itransition", "форма отклика недоступна (no_form)"),
    ("QA Automation Engineer (zVirt)", "Orion soft", "уже есть отклик"),
]


def main():
    # карта id -> item с письмом из approved-файлов
    by_id = {}
    for fn in ["approved_fresh.json", "approved_fresh2.json", "approved_fresh3.json"]:
        p = os.path.join(OUT, fn)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                for it in json.load(f):
                    by_id[str(it["id"])] = it
    with open(os.path.join(OUT, "candidates.json"), encoding="utf-8") as f:
        cand = {str(v["id"]): v for v in json.load(f)["candidates"]}

    applied = []
    for vid in SENT_IDS:
        it = by_id.get(vid) or cand.get(vid)
        if not it:
            continue
        item = dict(it)
        if vid == "138704092":
            item["letter"] = MORIZO_LETTER
        item.setdefault("letter", item.get("letter") or "")
        applied.append(item)

    skipped = []
    for name, comp, reason in SKIPPED:
        skipped.append({"name": name, "company": comp, "area": "удалённо", "compensation": None,
                        "url": "", "reason": reason})

    meta = {
        "Дата": "2026-11-19 (свежий прогон)",
        "Откликов отправлено": len(applied),
        "Лимит": 10,
        "Пропущено": len(skipped),
        "Примечание": "Отправлены: WorkWave, РБК, Фаззи Лоджик Лабс (антифрод), MediaSniper, Morizo. "
                      "Остальные свежие кандидаты либо уже были откликнуты ранее, либо форма недоступна.",
    }
    path = report_mod.report_path(OUT, "Владимир_Елагин")
    report_mod.write_report(path, applied, skipped, meta)
    print("report:", path, "| applied:", len(applied), "| skipped:", len(skipped))
    for a in applied:
        print("  +", a.get("name", "")[:40], "|", a.get("company", "")[:24])


if __name__ == "__main__":
    main()
