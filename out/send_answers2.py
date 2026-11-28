"""Вторая волна ответов на вопросы работодателей/ИИ."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession(); page = s.page

ANSWERS = [
    ("5807403849", "btn", "Бэк"),
    ("5807529543", "btn", "выше среднего"),
    ("5807607794", "text", "Да, работал с консолью Linux: grep и tail использовал для анализа логов и поиска ошибок в выводе приложений и автотестов, tail -f — для мониторинга логов в реальном времени при прогоне тестов."),
    ("5807603337", "text", "SQL-запросы составлял регулярно — для проверки данных в БД после операций через UI/API, валидации миграций и подготовки тестовых данных. Пример: проверка корректности операций в банковской системе — join нескольких таблиц, group by для агрегации, сравнение результата с ожидаемыми значениями из требований."),
    ("5807310462", "text", "С MongoDB напрямую в продакшене не работал — основной опыт в SQL-базах (PostgreSQL). Готов освоить MongoDB под задачу: принципы работы с БД и тестирования данных мне знакомы."),
    ("5807336832", "text", "Да, использую ИИ-инструменты в работе: для генерации и дополнения тест-кейсов, анализа требований и ТЗ, поиска краевых случаев, а также для ускорения написания и отладки автотестов. Всегда проверяю результат вручную — ИИ для меня помощник, а не замена тестированию."),
]

def dismiss():
    try:
        b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
        if b: b.click(timeout=1500); page.wait_for_timeout(500)
    except Exception: pass

results = {}
for cid, mode, value in ANSWERS:
    try:
        page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(7000)
        dismiss()
        if mode == "btn":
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
            ta.click(); page.wait_for_timeout(300)
            page.evaluate("""([sel, val]) => { const ta = document.querySelector(sel); const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set; setter.call(ta,val); ta.dispatchEvent(new Event('input',{bubbles:true})); ta.dispatchEvent(new Event('change',{bubbles:true})); }""", ["textarea[data-qa='text-input']", value])
            page.wait_for_timeout(600); ta.press("Enter")
        page.wait_for_timeout(4000)
        resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
        items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
        m = items[-1]; own = str(m.get("participantId"))=="160893326"
        # ищем наше сообщение в последних 3
        sent_ok = any(str(x.get("participantId"))=="160893326" and value[:25].lower() in (x.get("text") or "").lower() for x in items[-3:])
        results[cid] = {"status": "ok" if sent_ok else "verify_fail", "last_own": own, "tail": (m.get("text") or "")[:100]}
        print(cid, "OK" if sent_ok else "VERIFY_FAIL", "|", (m.get("text") or "")[:90].replace("\n"," "), flush=True)
    except Exception as e:
        results[cid] = {"status":"err","err":str(e)[:120]}; print(cid,"ERR",str(e)[:100],flush=True)
    time.sleep(5)

json.dump(results, open("/home/ubuntu/hh_bot/out/answers2_result.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", flush=True)
s.close()
