"""Тест API chat_data через context.request."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
# убедимся, что мы на hh.ru (для cookies)
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

url = "https://chatik.hh.ru/chatik/api/chat_data?chatId=5807336603&reason=connect&do_not_track_session_events=false"
try:
    resp = s.context.request.get(url, headers={"Accept": "application/json"})
    print("STATUS", resp.status)
    body = resp.text()
    print("LEN", len(body))
    print(body[:2000])
except Exception as e:
    print("ERR", type(e).__name__, str(e)[:300])
s.close()
