"""Ответить рекрутеру Норд Клан + полный повторный скан новых вопросов."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession(); page = s.page
CID = "5807602728"
TEXT = ("Хочу расширить опыт в автоматизации и продуктовой разработке, интересны проекты с современным стеком "
        "(Java, Kafka, CI/CD). Текущая роль даёт сильный бэкграунд в UAT/CRM/Camunda, и я открыт к новым вызовам и задачам.")
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=1500); page.wait_for_timeout(600)
except Exception: pass
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(300)
page.evaluate("""([sel, val]) => { const ta = document.querySelector(sel); const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set; setter.call(ta,val); ta.dispatchEvent(new Event('input',{bubbles:true})); ta.dispatchEvent(new Event('change',{bubbles:true})); }""", ["textarea[data-qa='text-input']", TEXT])
page.wait_for_timeout(600); ta.press("Enter"); page.wait_for_timeout(4000)
resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
print("NORD_LAST", "OWN" if str(items[-1].get("participantId"))=="160893326" else "OTHER", "|", (items[-1].get("text") or "")[:100].replace("\n"," "))
s.close()
