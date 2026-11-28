"""Собрать все чаты через API /chatik/api/chats с пагинацией."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

BASE = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
all_chats = {}
cursor = None
page_num = 0
while True:
    url = BASE + (f"&from={cursor}" if cursor else "")
    resp = s.context.request.get(url, headers={"Accept": "application/json"})
    if resp.status != 200:
        print("ERR", resp.status, url[:120])
        break
    body = resp.json()
    chats = body.get("chats", {})
    items = chats.get("items", [])
    print(f"page {page_num}: {len(items)} chats", flush=True)
    for c in items:
        cid = str(c["id"])
        all_chats[cid] = c
    cursor = chats.get("nextFrom")
    page_num += 1
    if not cursor or not items or page_num > 20:
        break
    time.sleep(0.5)

# display info
disp = {}
# сохраним сырой body последнего? лучше отдельно запросить нельзя — display info приходит в каждом ответе
# сохраним все
out = {"chats": all_chats}
with open("/home/ubuntu/hh_bot/out/all_chats_api.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
print("TOTAL", len(all_chats))
s.close()
