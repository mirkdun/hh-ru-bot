"""Автоответчик на вопросы ИИ-помощника/работодателей в чатах hh.ru.
Сканирует чаты через API, отвечает по правилам, проверяет отправку."""
import sys, json, time, re
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

OWN_ID = "160893326"
SALARY = "Мои ожидания — от 200 000 ₽ gross, финальная сумма обсуждается с учётом задач, пакета и премий."
YEARS = "5 лет"
JENKINS = "Да, есть опыт работы с Jenkins: настройка и поддержка CI/CD-пайплайнов, автозапуск автотестов по расписанию и по коммитам, интеграция с Git, Maven и Docker. Jenkins использовал в текущих проектах для автоматизации сборки и прогона тестов."
TESTOPS = "Использовал TestOps как систему управления тестированием: хранение и актуализация тест-кейсов, связывание тестов с требованиями (traceability), учёт результатов прогонов, интеграция с CI/CD и Allure-отчётами. Это позволяло контролировать покрытие требований и быстро находить непротестированные участки."
MONGO = "С MongoDB напрямую в продакшене не работал — основной опыт в SQL-базах (PostgreSQL). Готов освоить MongoDB под задачу: принципы работы с БД и тестирования данных мне знакомы."
OAUTH = "Да, работал с OAuth2/OIDC/JWT в банковских проектах (Сбербанк): тестировал авторизацию и аутентификацию, проверял выпуск и валидацию access/refresh-токенов, сценарии истечения и обновления, scopes и права доступа."
TESTDESIGN = "Применяю equivalence partitioning и boundary value analysis для функционального и API-тестирования, decision tables для сложной бизнес-логики, pairwise для комбинаторного покрытия, state transition для сценариев с состояниями, а также checklist-based и exploratory тестирование. Это помогает сокращать число тест-кейсов без потери покрытия и находить граничные случаи."
SQLQUERIES = "SQL-запросы составлял регулярно — для проверки данных в БД после операций через UI/API, валидации миграций и подготовки тестовых данных. Пример: проверка корректности операций в банковской системе — join нескольких таблиц, group by для агрегации, сравнение результата с ожидаемыми значениями из требований."
LINUX = "Да, работал с консолью Linux: grep и tail использовал для анализа логов и поиска ошибок в выводе приложений и автотестов, tail -f — для мониторинга логов в реальном времени при прогоне тестов."
AI = "Да, использую ИИ-инструменты в работе: для генерации и дополнения тест-кейсов, анализа требований и ТЗ, поиска краевых случаев, а также для ускорения написания и отладки автотестов. Всегда проверяю результат вручную — ИИ для меня помощник, а не замена тестированию."
INTERACTION = "На последнем проекте (Ростелеком, UAT/CRM/Camunda) плотно взаимодействовал с аналитиками и разработчиками: участвовал в обсуждении требований и ТЗ до начала разработки, уточнял неоднозначности, согласовывал тест-планы и критерии приёмки. Пример: при изменении интеграционной логики выявил расхождение между ТЗ и реализацией, провёл встречу с аналитиком и разработчиком, зафиксировал корректное поведение и обновил тест-кейсы до начала тестирования."
EDUCATION = "Высшее образование получил в Российском университете транспорта (Москва). Специальность не ИТ, но весь профессиональный опыт — в IT-сфере: 5 лет в QA, включая финтех и автоматизацию."
TESTASSIGN = "Да, тестовое задание выполнил и отправил вместе с откликом — ответы по API-тестированию (XML→JSON, валидация, PostgreSQL/ClickHouse, Kafka). Готов предоставить дополнительные детали или выполнить дополнительное задание."
KAFKA = "Да, работал с Kafka в проектах (в т.ч. в Сбербанке): тестировал продюсеров и консьюмеров, проверял доставку сообщений, порядок, дедупликацию, ошибки и ретраи, а также интеграцию через REST/API. Использовал для проверки асинхронных сценариев и отказоустойчивости."
DOCKER = "Да, работал с Docker и Kubernetes: разворачивал тестовые окружения, готовил контейнеры для автотестов, использовал в CI/CD для изоляции прогонов. С Kubernetes — базовый опыт (деплой, просмотр логов подов, namespace)."
API = "Да, API-тестирование — одна из ключевых моих компетенций: REST Assured, Postman, проверка контрактов, статусов, схем данных, граничных случаев и негативных сценариев. Работал с банковскими API (Сбербанк) и микросервисами."
AUTOMATION = "Автоматизация — мой основной профиль: Java, REST Assured (API), Selenium/Selenide (UI), JUnit, CI/CD. Пишу и поддерживаю автотесты, выношу данные в конфиги, интегрирую с Jenkins и Allure/TestOps для отчётности."
MANUAL = "Ручное тестирование — мой базовый опыт (5 лет): функциональное, регрессионное, интеграционное, smoke, тест-дизайн, чек-листы, тестовая документация, работа с дефектами полным циклом. Работал в финтехе (Сбербанк) и продуктовых командах."
PYTHON = "С Python в автоматизации не работал — мой стек автоматизации на Java (REST Assured, Selenium/Selenide, JUnit). Готов освоить Python при необходимости, основы тестирования и API знаю."
CSHARP = "С C# не работал — мой стек автоматизации на Java (REST Assured, Selenium/Selenide, JUnit). Готов осваивать новые языки при необходимости."
MOBILE = "Мобильное тестирование (Android/iOS) в продакшене не вёл — основной опыт веб и backend (API, БД). Готов осваивать мобильные инструменты при необходимости."
LOAD = "Нагрузочное тестирование в продакшене не вёл — мой фокус функциональное, интеграционное, API и UI-автоматизация. Готов изучить инструменты (JMeter, Gatling) под задачу."
SECURITY = "Пентест и информационную безопасность как отдельное направление не вёл — мой профиль функциональное/API/UI-тестирование и автоматизация. Тестировал авторизацию, доступы и права на уровне функционала."
POSTMAN = "Да, активно использую Postman для API-тестирования: создание коллекций, тестов на JSON-схемы, статус-коды, авторизацию, окружения и переменные. Также проверяю контракты и интеграции микросервисов."
GRAPHQL = "С GraphQL напрямую не работал — основной опыт REST API. Готов освоить GraphQL под задачу, принципы API-тестирования применимы."
ENGLISH = "Английский — на уровне чтения технической документации и переписки. Работал с иностранными коллегами в распределённых командах."
DDLDML = "Да, умею писать DDL и DML запросы: SELECT, INSERT, UPDATE, DELETE, JOIN, GROUP BY, HAVING, подзапросы, CTE, UNION; DDL — CREATE/ALTER/DROP TABLE, индексы, constraints. Использовал в PostgreSQL для проверки данных после операций, подготовки тестовых данных и валидации миграций."

# правила: (regex по lower тексту вопроса, ответ)  ответ = ("text", str) | ("button", str)
RULES = [
    (r"коммерческий опыт тестирования на java", ("button", "Больше 1 года")),
    (r"планируете работать в россии", ("button", "да, буду работать из РФ")),
    (r"уровень владения sql", ("button", "выше среднего")),
    (r"опыт автоматизации тестирования на java", ("button", "да, от 2 лет")),
    (r"больше тестируете бэк или фронт", ("button", "Бэк")),
    (r"подтвердить свой стаж", ("button", "да")),
    (r"ожидания по заработной плате|зарплат|доход|вилка|оклад", ("text", SALARY)),
    (r"сколько лет|лет вы уже работаете|стаж в тестирован|опыт работы тестировщиком", ("text", YEARS)),
    (r"jenkins|ci/cd|ci cd", ("text", JENKINS)),
    (r"testops|allure", ("text", TESTOPS)),
    (r"mongodb", ("text", MONGO)),
    (r"oauth|oidc|jwt", ("text", OAUTH)),
    (r"тест-дизайн|техники тест|тест дизайн", ("text", TESTDESIGN)),
    (r"join|group by|sql-запрос|sql запрос", ("text", SQLQUERIES)),
    (r"ddl|dml", ("text", DDLDML)),
    (r"linux|grep|tail|консол", ("text", LINUX)),
    (r"искусственный интеллект|ии в|ии-инструмент", ("text", AI)),
    (r"аналитик|разработчик", ("text", INTERACTION)),
    (r"образование|вуз|высшее|университет", ("text", EDUCATION)),
    (r"тестовое задание", ("text", TESTASSIGN)),
    (r"kafka", ("text", KAFKA)),
    (r"docker|kubernetes|k8s", ("text", DOCKER)),
    (r"api|rest", ("text", API)),
    (r"автоматизац|selenium|sellenide|autotest|aqua", ("text", AUTOMATION)),
    (r"ручн|функциональн", ("text", MANUAL)),
    (r"python", ("text", PYTHON)),
    (r"c#|\.net|csharp", ("text", CSHARP)),
    (r"мобильн|android|ios", ("text", MOBILE)),
    (r"нагрузочн|load|jmeter|gatling", ("text", LOAD)),
    (r"безопасн|пентест|security", ("text", SECURITY)),
    (r"postman", ("text", POSTMAN)),
    (r"graphql", ("text", GRAPHQL)),
    (r"английск", ("text", ENGLISH)),
]

INFO_PAT = ["ваши ответы отправлены", "передали их работодателю", "мы передали", "остаемся на связи",
            "изучим информацию", "вернемся с предложением", "спасибо за ответы", "всё записал", "все записал"]
REJECT_PAT = ["не готовы пригласить", "не можем пригласить", "закрыли", "не готовы двигаться", "not ready to invite"]

def norm(t): return (t or "").replace("\u00a0", " ").replace("\n", " ").strip()

def is_question(text, buttons):
    low = norm(text).lower()
    if any(k in low for k in INFO_PAT): return False
    if any(k in low for k in REJECT_PAT): return False
    if buttons: return True
    return any(h in low for h in ["?", "расскажите", "хотел бы узнать", "планируете", "сколько", "есть ли",
                                  "какой", "какие", "ожидания", "подтвердить", "работали ли", "использовали ли",
                                  "применяете", "владеете", "сможете", "готовы"])

def match_answer(text):
    low = norm(text).lower()
    for pat, ans in RULES:
        if re.search(pat, low):
            return ans
    return None

def fetch_chats(s):
    page = s.page
    page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
    page.wait_for_timeout(4000)
    BASE = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
    chats = {}; cursor = None
    for _ in range(25):
        url = BASE + (f"&from={cursor}" if cursor else "")
        resp = s.context.request.get(url, headers={"Accept": "application/json"})
        if resp.status != 200: break
        body = resp.json(); items = body.get("chats", {}).get("items", [])
        for c in items: chats[str(c["id"])] = c
        cursor = body.get("chats", {}).get("nextFrom")
        if not cursor or not items: break
        time.sleep(0.2)
    return chats

def send_answer(s, page, cid, mode, value):
    page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=25000)
    page.wait_for_timeout(6500)
    try:
        b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
        if b: b.click(timeout=1500); page.wait_for_timeout(500)
    except Exception: pass
    if mode == "button":
        clicked = False
        for b in page.query_selector_all('button'):
            try:
                if (b.inner_text() or "").strip() == value:
                    b.click(timeout=3000); clicked = True; break
            except Exception: pass
        if not clicked:
            ta = page.query_selector('textarea[data-qa="text-input"]')
            ta.click(); page.wait_for_timeout(300); ta.fill(value); page.wait_for_timeout(400); ta.press("Enter")
    else:
        ta = page.query_selector('textarea[data-qa="text-input"]')
        if not ta: return {"status": "no_input"}
        ta.click(); page.wait_for_timeout(300)
        page.evaluate("""([sel,val])=>{const ta=document.querySelector(sel);const setter=Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set;setter.call(ta,val);ta.dispatchEvent(new Event('input',{bubbles:true}));ta.dispatchEvent(new Event('change',{bubbles:true}));}""", ["textarea[data-qa='text-input']", value])
        page.wait_for_timeout(600); ta.press("Enter")
    page.wait_for_timeout(4000)
    # проверка
    try:
        resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
        items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
        sent_ok = any(str(x.get("participantId"))==OWN_ID and value[:25].lower() in (x.get("text") or "").lower() for x in items[-3:])
        return {"status": "ok" if sent_ok else "verify_fail"}
    except Exception as e:
        return {"status": "verify_err", "err": str(e)[:80]}

def main():
    s = HhSession(); page = s.page
    chats = fetch_chats(s)
    print("CHATS", len(chats), flush=True)
    candidates = []
    for cid, c in chats.items():
        lm = c.get("lastMessage") or {}
        pid = str(lm.get("participantId") or "")
        if pid == OWN_ID: continue
        text = lm.get("text") or ""
        if not norm(text): continue
        buttons = [b.get("text") for b in ((lm.get("actions") or {}).get("text_buttons") or [])]
        if not is_question(text, buttons): continue
        ct = lm.get("creationTime") or ""
        # только свежие (последние 3 дня), чтобы не отвечать в старых чатах
        try:
            from datetime import datetime, timezone, timedelta
            dt = datetime.fromisoformat(ct.replace("Z", "+00:00"))
            if dt < datetime.now(timezone.utc) - timedelta(days=3):
                continue
        except Exception:
            pass
        candidates.append({"cid": cid, "text": norm(text)[:200], "buttons": buttons, "creation": ct})
    print("CANDIDATES", len(candidates), flush=True)
    answered, skipped = [], []
    for cand in candidates:
        cid = cand["cid"]
        ans = match_answer(cand["text"])
        if not ans:
            skipped.append(cand); print("SKIP(no_rule)", cid, cand["text"][:90], flush=True); continue
        mode, value = ans
        r = send_answer(s, page, cid, mode, value)
        r.update(cand)
        if r["status"] == "ok":
            answered.append(r); print("OK", cid, "|", value[:60], flush=True)
        else:
            skipped.append(r); print("FAIL", cid, r["status"], flush=True)
        time.sleep(4)
    json.dump({"answered": answered, "skipped": skipped}, open("/home/ubuntu/hh_bot/out/auto_answer_result.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE answered=", len(answered), "skipped=", len(skipped), flush=True)
    s.close()

if __name__ == "__main__":
    main()
