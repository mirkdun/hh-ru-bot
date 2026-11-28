"""Третья волна ответов."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession(); page = s.page
ANSWERS = [
    ("5807403849", "btn", "да"),
    ("5807529543", "btn", "да, от 2 лет"),
    ("5807607794", "text", "Да, тестовое задание выполнил и отправил вместе с откликом — ответы по API-тестированию (XML→JSON, валидация, PostgreSQL/ClickHouse, Kafka). Готов предоставить дополнительные детали или выполнить дополнительное задание."),
    ("5807603337", "text", "На последнем проекте (Ростелеком, UAT/CRM/Camunda) плотно взаимодействовал с аналитиками и разработчиками: участвовал в обсуждении требований и ТЗ до начала разработки, уточнял неоднозначности, согласовывал тест-планы и критерии приёмки. Пример: при изменении интеграционной логики выявил расхождение между ТЗ и реализацией, провёл встречу с аналитиком и разработчиком, зафиксировал корректное поведение и обновил тест-кейсы до начала тестирования."),
    ("5807310462", "text", "Да, работал с OAuth2/OIDC/JWT в банковских проектах (Сбербанк): тестировал авторизацию и аутентификацию, проверял выпуск и валидацию access/refresh-токенов, сценарии истечения и обновления, scopes и права доступа."),
    ("5807336832", "text", "Применяю equivalence partitioning и boundary value analysis для функционального и API-тестирования, decision tables для сложной бизнес-логики, pairwise для комбинаторного покрытия, state transition для сценариев с состояниями, а также checklist-based и exploratory тестирование. Это помогает сокращать число тест-кейсов без потери покрытия и находить граничные случаи."),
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
        page.wait_for_timeout(7000); dismiss()
        if mode == "btn":
            clicked = False
            for b in page.query_selector_all('button'):
                try:
                    if (b.inner_text() or "").strip() == value:
                        b.click(timeout=3000); clicked=True; break
                except Exception: pass
            if not clicked:
                ta = page.query_selector('textarea[data-qa="text-input"]'); ta.click(); page.wait_for_timeout(300); ta.fill(value); page.wait_for_timeout(400); ta.press("Enter")
        else:
            ta = page.query_selector('textarea[data-qa="text-input"]'); ta.click(); page.wait_for_timeout(300)
            page.evaluate("""([sel,val])=>{const ta=document.querySelector(sel);const setter=Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set;setter.call(ta,val);ta.dispatchEvent(new Event('input',{bubbles:true}));ta.dispatchEvent(new Event('change',{bubbles:true}));}""", ["textarea[data-qa='text-input']", value])
            page.wait_for_timeout(600); ta.press("Enter")
        page.wait_for_timeout(4000)
        resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
        items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
        sent_ok = any(str(x.get("participantId"))=="160893326" and value[:25].lower() in (x.get("text") or "").lower() for x in items[-3:])
        m = items[-1]
        results[cid] = {"status":"ok" if sent_ok else "verify_fail","tail":(m.get("text") or "")[:90]}
        print(cid, "OK" if sent_ok else "VERIFY_FAIL", "|", (m.get("text") or "")[:90].replace("\n"," "), flush=True)
    except Exception as e:
        results[cid]={"status":"err","err":str(e)[:120]}; print(cid,"ERR",str(e)[:100],flush=True)
    time.sleep(5)
json.dump(results, open("/home/ubuntu/hh_bot/out/answers3_result.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", flush=True)
s.close()
