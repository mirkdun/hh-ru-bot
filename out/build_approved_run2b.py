#!/usr/bin/env python3
"""Собирает out/approved_run2b.json: вторая волна новых кандидатов + письма."""
import json
import os

ROOT = "/home/ubuntu/hh_bot"
SIG = ", Владимир Елагин, +7 993 535-82-20, @mirk44"

LETTERS = {
    "137578424": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Интересна высоконагруженная платформа Честный Знак. Опыт в финтехе (Сбербанк: банковские микросервисы, Kafka, транзакции) и продуктовых командах (Ростелеком). Стек близок: JVM (Java/Kotlin), REST API, SQL/PostgreSQL, Docker, Kubernetes, CI/CD, Git. Тестировал микросервисную архитектуру, интеграции и релизы, работал с логами (Kibana). Полный цикл: ручное, API и автотесты. Буду рад масштабной системе маркировки. С уважением" + SIG,
    "138604608": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Интересны инфраструктурные продукты: виртуализация, облачные платформы. Опыт: Linux, Docker, Kubernetes, Git, SQL, ручное и автоматизированное тестирование, REST API, CI/CD. Тестировал надёжность релизов и интеграций в финтехе (Сбербанк) и продуктовых командах (Ростелеком), работал с логами (Kibana). Внимателен к жизненным циклам, обновлениям и пакетным базам. Готов развивать качество платформы BASIS. С уважением" + SIG,
    "139481674": "Здравствуйте! Владимир Елагин, ведущий специалист по тестированию, 5 лет опыта, удалённо. В Ростелекоме выстраивал процессы тестирования и критерии качества, планировал работы, менторил коллег, отвечал за качество высоконагруженных систем (CRM, UAT, Camunda). Опыт в финтехе (Сбербанк: WAY4, Kafka, микросервисы). Ручное и автоматизированное тестирование, Java, SQL, REST API, CI/CD. Управление командой и развитие QA-практик — моя текущая зона. Буду рад роли QA Team Lead в Neklo. С уважением" + SIG,
}

ORDER = ["137578424", "138604608", "139481674"]


def main():
    with open(os.path.join(ROOT, "out", "candidates.json"), encoding="utf-8") as f:
        cand = json.load(f)["candidates"]
    by_id = {str(v["id"]): v for v in cand}
    out = []
    missing = []
    for vid in ORDER:
        v = by_id.get(vid)
        if not v:
            missing.append(vid)
            continue
        item = dict(v)
        item["letter"] = LETTERS.get(vid, "")
        item["letter_words"] = len(item["letter"].split())
        out.append(item)
    path = os.path.join(ROOT, "out", "approved_run2b.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("written:", len(out), "missing:", missing)
    for it in out:
        print(it["id"], it["letter_words"], "w |", (it.get("name") or "")[:45], "|", (it.get("company") or "")[:25])


if __name__ == "__main__":
    main()
