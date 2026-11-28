"""ГНИВЦ: ждать разблокировки (AI_ASSISTANT_TYPING) и добавить письмо."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
CID = "5807603337"; VID = "139544165"
letter = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json"))[VID]
s = HhSession(); page = s.page

def wp():
    r = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
    c = r.json().get("chat", {})
    return (c.get("writePossibility") or {}).get("name")

for i in range(20):
    w = wp()
    print("poll", i, w, flush=True)
    if w == "ENABLED_FOR_ALL":
        break
    time.sleep(15)
else:
    print("TIMEOUT still disabled")
    s.close(); raise SystemExit

# добавляем письмо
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
btn.click(); page.wait_for_timeout(4000)
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(400)
ta.fill(letter); page.wait_for_timeout(600)
send = page.query_selector('button[data-qa="chatik-do-send-message"]')
print("sendDis:", send.disabled if send else None)
if send and not send.disabled:
    send.click()
else:
    ta.press("Enter")
page.wait_for_timeout(7000)
resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
items=(resp.json().get("chat",{}).get("messages") or {}).get("items",[])
own=[m for m in items[-5:] if str(m.get("participantId"))=="160893326"]
ok=any("АИС Налог" in (m.get("text") or "") for m in own[-2:])
print("RESULT","OK" if ok else "FAIL")
json.dump({"status":"ok" if ok else "fail"}, open("/home/ubuntu/hh_bot/out/gnivc_letter_result.json","w"))
s.close()
