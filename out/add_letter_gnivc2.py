"""Добавить письмо ГНИВЦ через реальные клавиатурные события."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
CID = "5807603337"; VID = "139544165"
letter = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json"))[VID]
s = HhSession(); page = s.page
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(400)
except Exception: pass
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
print("btn:", bool(btn))
if not btn:
    s.close(); raise SystemExit
btn.click(); page.wait_for_timeout(3500)
ta = page.query_selector('textarea[data-qa="text-input"]')
print("ta:", bool(ta))
ta.click(); page.wait_for_timeout(500)
# печатаем реальными нажатиями
page.keyboard.type(letter, delay=8)
page.wait_for_timeout(800)
# проверим, что текст в поле
val = page.evaluate("() => { const t=document.querySelector('textarea[data-qa=\\'text-input\\']'); return t ? t.value.length : -1; }")
print("field len before enter:", val)
page.keyboard.press("Enter")
page.wait_for_timeout(6000)
# проверка через API
resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
own = [m for m in items[-4:] if str(m.get("participantId"))=="160893326"]
last = own[-1] if own else {}
print("API last own:", (last.get("text") or "")[:100].replace("\n"," "))
ok = "АИС Налог" in (last.get("text") or "")
print("OK" if ok else "FAIL")
json.dump({"status":"ok" if ok else "fail"}, open("/home/ubuntu/hh_bot/out/gnivc_letter_result.json","w"))
s.close()
