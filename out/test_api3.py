"""Тест API списка чатов /chatik/api/chats."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

url = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
resp = s.context.request.get(url, headers={"Accept": "application/json"})
print("STATUS", resp.status)
body = resp.json()
# структура
print("KEYS", list(body.keys()) if isinstance(body, dict) else type(body))
chats = body.get("chats") or body.get("items") or []
print("N_CHATS", len(chats))
if chats:
    c = chats[0]
    print("CHAT_KEYS", list(c.keys()))
    print(json.dumps(c, ensure_ascii=False)[:1500])
# курсор
for k in ("cursor", "nextCursor", "lastCursor", "from"):
    if k in body:
        print("CURSOR", k, body[k])
s.close()
