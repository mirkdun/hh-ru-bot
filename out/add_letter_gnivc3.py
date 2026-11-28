"""Отправить письмо ГНИВЦ: панель + клик по кнопке отправки."""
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
print("btn:", bool(btn)); btn.click(); page.wait_for_timeout(3500)
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(400)
page.keyboard.type(letter, delay=6)
page.wait_for_timeout(800)
val = page.evaluate("() => document.querySelector('textarea[data-qa=\\'text-input\\']').value.length")
print("typed len:", val)
send = page.query_selector('button[data-qa="chatik-do-send-message"]')
print("send btn:", bool(send))
if send:
    send.click()
else:
    ta.press("Enter")
page.wait_for_timeout(7000)
resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
own = [m for m in items[-5:] if str(m.get("participantId"))=="160893326"]
for m in own[-2:]:
    print("OWN:", (m.get("text") or "")[:90].replace("\n"," "))
ok = any("АИС Налог" in (m.get("text") or "") for m in own[-2:])
print("RESULT", "OK" if ok else "FAIL")
json.dump({"status":"ok" if ok else "fail"}, open("/home/ubuntu/hh_bot/out/gnivc_letter_result.json","w"))
page.screenshot(path="/home/ubuntu/hh_bot/out/gnivc_after.png")
s.close()
