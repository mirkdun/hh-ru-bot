"""Тест API списка чатов: структура chats."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

url = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
body = s.context.request.get(url, headers={"Accept": "application/json"}).json()
chats = body["chats"]
print("TYPE", type(chats))
if isinstance(chats, dict):
    keys = list(chats.keys())
    print("N", len(keys), "FIRST_KEYS", keys[:5])
    c = chats[keys[0]]
    print("ITEM_KEYS", list(c.keys()) if isinstance(c, dict) else type(c))
    print(json.dumps(c, ensure_ascii=False)[:2000])
print("DISPLAY_INFO", json.dumps(body.get("chatsDisplayInfo"), ensure_ascii=False)[:800])
print("RESOURCES keys", list(body.get("resources", {}).keys()))
s.close()
