"""Изучить API списка чатов filter_clusters."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

for url in [
    "https://chatik.hh.ru/chatik/api/filter_clusters?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false",
]:
    resp = s.context.request.get(url, headers={"Accept": "application/json"})
    print("STATUS", resp.status, "URL", url[:80])
    body = resp.text()
    print("LEN", len(body))
    print(body[:3000])
    print("...")
s.close()
