#!/usr/bin/env python3
"""Третий заход: approved_fresh3.json."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIG = ", Владимир Елагин, +7 993 535-82-20"

LETTERS = {
    "138704092": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Автотесты на Java: Selenide, Selenium, JUnit, REST Assured; API (REST, Postman, Swagger), SQL/PostgreSQL, Kafka, Jenkins, Jira. Есть опыт ручного тестирования и полного цикла: функциональное, регрессионное, интеграционное. В Сбербанке тестировал банковские сервисы (проект для крупного банка — мой профиль), в Ростелекоме — продуктовые команды. Финтех и e-commerce — сильные домены. Буду рад проекту Morizo. С уважением" + SIG,
    "138721365": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Интересна автоматизация тестирования инфраструктурного ПО (виртуализация, частные облака). Опыт: Java-автотесты (REST Assured, JUnit), Selenium, Docker, Kubernetes, Linux, Git, GitLab CI/Jenkins, SQL; ручное тестирование сложных сценариев. Готов работать с Python/pytest/Playwright для API и E2E. Тестировал надёжность релизов в финтехе (Сбербанк) и продуктовых командах (Ростелеком). Буду рад продукту zVirt. С уважением" + SIG,
}

ORDER = ["138704092", "138721365"]


def main():
    with open(os.path.join(ROOT, "out", "candidates.json"), encoding="utf-8") as f:
        cand = json.load(f)["candidates"]
    by_id = {str(v["id"]): v for v in cand}
    out = []
    for vid in ORDER:
        v = by_id.get(vid)
        if not v:
            print("MISSING", vid)
            continue
        item = dict(v)
        item["letter"] = LETTERS[vid]
        item["letter_words"] = len(item["letter"].split())
        out.append(item)
    path = os.path.join(ROOT, "out", "approved_fresh3.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("written:", len(out))


if __name__ == "__main__":
    main()
