#!/usr/bin/env python3
"""Второй заход: approved_fresh2.json — good-fit кандидаты + персональные письма."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIG = ", Владимир Елагин, +7 993 535-82-20"

LETTERS = {
    "138879304": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо, финтех-домен (Сбербанк). По тестовому заданию: API с XML-запросом и JSON-ответом я бы проверял через Postman/SoapUI — валидные и граничные XML (битая разметка, кодировки, пустые и максимальные значения), схему JSON-ответа, коды ошибок и таймауты; данные сверял бы в PostgreSQL/ClickHouse, асинхронные события — по Kafka. Ручное и API-тестирование, REST/SOAP, Jira/TestIT. Буду рад антифрод-системе для банков. С уважением" + SIG,
    "131665795": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Интересна автоматизация тестирования инфраструктурных платформ. Опыт: Kubernetes, Docker, Linux, Git, SQL, REST API, CI/CD; ручное и автоматизированное тестирование, регрессионные прогоны, локализация и разбор дефектов. Тестировал надёжность релизов и интеграций в финтехе (Сбербанк) и продуктовых командах (Ростелеком). Basis Virtual Protect (резервное копирование кластеров Kubernetes и ВМ) — близкая мне область. Готов развивать автотесты платформы и API. С уважением" + SIG,
    "139549256": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Ручное, функциональное и регрессионное тестирование, API (Postman, REST, Swagger), анализ логов и клиент-серверной архитектуры, тестовая документация. Разрабатываю автотесты на Java (Selenium, REST Assured, JUnit), проверяю соответствие макетам, локализую дефекты (front/back/сервер). Опыт в финтехе (Сбербанк) и продуктовых командах (Ростелеком), релизное сопровождение. Буду рад продуктам MediaSniper. С уважением" + SIG,
    "138601952": "Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Автоматизация на Java: Selenium, REST Assured, JUnit; ручное и API-тестирование, CI/CD. Опыт построения и поддержки автотестов, расширения покрытия, разбора «плавающих» падений. В Сбербанке и Ростелекоме выстраивал QA-процессы, сокращал регрессионный прогон на 25%. Готов к задачам автоматизации в геймдеве/системной разработке, быстро вникаю в домен. Отчётность перед Lead Automation Engineer — комфортный формат. С уважением" + SIG,
}

ORDER = ["138879304", "131665795", "139549256", "138601952"]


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
    path = os.path.join(ROOT, "out", "approved_fresh2.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("written:", len(out))
    for it in out:
        print(it["id"], it["letter_words"], "w |", it["name"][:45], "|", (it.get("company") or "")[:22])


if __name__ == "__main__":
    main()
