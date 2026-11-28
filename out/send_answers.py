"""Отправка ответов на вопросы работодателей/ИИ в чатах hh.ru через DOM."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page

# (chat_id, mode, value)  mode: 'btn' или 'text'
ANSWERS = [
    ("5807403849", "btn", "Больше 1 года"),
    ("5807529543", "btn", "да, буду работать из РФ"),
    ("5807336832", "text", "5 лет"),
    ("5807310462", "text", "Использовал TestOps как систему управления тестированием: хранение и актуализация тест-кейсов, связывание тестов с требованиями (traceability), учёт результатов прогонов, интеграция с CI/CD и Allure-отчётами. Это позволяло контролировать покрытие требований и быстро находить непротестированные участки."),
    ("5807603337", "text", "Применял equivalence partitioning и boundary value analysis для функционального и API-тестирования, decision tables для сложной бизнес-логики, pairwise для комбинаторного покрытия конфигураций, а также state transition и use-case based техники для сценариев. Это помогало сокращать число тест-кейсов без потери покрытия и целенаправленно искать граничные случаи и ошибки в переходах состояний."),
    ("5807607794", "text", "Да, пишу запросы самостоятельно: join (inner/left/right/full, по нескольким условиям), group by с агрегатами (count, sum, avg, having), подзапросы и CTE. Использовал в PostgreSQL на проектах для проверки корректности данных после миграций и для подготовки тестовых выборок при API-тестировании."),
    ("5807602728", "text", "Здравствуйте! Да, чат отслеживаю. Буду рад обсудить вакансии. Мой профиль: 5 лет в QA — ручное, API и автоматизация тестирования на Java (REST Assured, Selenium/Selenide, JUnit), опыт в финтехе и продуктовых командах. Telegram: @mirk44, +7 993 535-82-20."),
]

def dismiss_cookies():
    try:
        btn = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
        if btn:
            btn.click(timeout=1500)
            page.wait_for_timeout(600)
    except Exception:
        pass

def last_own_text():
    # через API
    try:
        resp = s.context.request.get(
            f"https://chatik.hh.ru/chatik/api/chat_data?chatId=CID&reason=connect&do_not_track_session_events=false"
            .replace("CID", current_cid), headers={"Accept": "application/json"})
        body = resp.json()
        items = (body.get("chat", {}).get("messages") or {}).get("items", [])
        if not items: return ""
        m = items[-1]
        pd = m.get("participantDisplay") or {}
        own = str(m.get("participantId")) == "160893326"
        return ("OWN" if own else "OTHER", (m.get("text") or ""))
    except Exception as e:
        return ("ERR", str(e)[:100])

results = {}
for cid, mode, value in ANSWERS:
    current_cid = cid
    try:
        page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(7000)
        dismiss_cookies()
        sent = False
        if mode == "btn":
            # клик по кнопке с точным текстом
            btns = page.query_selector_all('button')
            for b in btns:
                try:
                    t = (b.inner_text() or "").strip()
                    if t == value:
                        b.click(timeout=3000)
                        sent = True
                        break
                except Exception:
                    continue
            if not sent:
                # fallback: ввести текст
                ta = page.query_selector('textarea[data-qa="text-input"]')
                if ta:
                    ta.click(); page.wait_for_timeout(300)
                    ta.fill(value); page.wait_for_timeout(400)
                    ta.press("Enter"); sent = True
        else:
            ta = page.query_selector('textarea[data-qa="text-input"]')
            if not ta:
                results[cid] = {"status": "no_input"}; print(cid, "no_input", flush=True); continue
            ta.click(); page.wait_for_timeout(300)
            # native setter
            page.evaluate("""([sel, val]) => {
              const ta = document.querySelector(sel);
              const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
              setter.call(ta, val);
              ta.dispatchEvent(new Event('input', {bubbles: true}));
              ta.dispatchEvent(new Event('change', {bubbles: true}));
            }""", ["textarea[data-qa='text-input']", value])
            page.wait_for_timeout(600)
            ta.press("Enter")
            sent = True
        page.wait_for_timeout(4000)
        # проверка через API
        who, txt = last_own_text()
        ok = who == "OWN" and value[:30].lower() in txt.lower()
        results[cid] = {"status": "ok" if ok else "verify_fail", "who": who, "tail": txt[:120]}
        print(cid, "OK" if ok else "VERIFY_FAIL", "|", txt[:100].replace("\n"," "), flush=True)
    except Exception as e:
        results[cid] = {"status": "err", "err": str(e)[:150]}
        print(cid, "ERR", str(e)[:120], flush=True)
    time.sleep(5)

with open("/home/ubuntu/hh_bot/out/answers_result.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print("DONE", flush=True)
s.close()
