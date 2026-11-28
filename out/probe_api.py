"""Перехват API-запросов чата chatik.hh.ru."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CID = sys.argv[1] if len(sys.argv) > 1 else "5807336603"
s = HhSession()
page = s.page

hits = []
def on_response(resp):
    u = resp.url
    if "chatik.hh.ru" in u and ("/api" in u or "message" in u or "/v1" in u or "/chat" in u):
        hits.append((resp.status, resp.request.method, u[:200]))
page.on("response", on_response)

page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(12000)
seen = set()
for st, m, u in hits:
    if u in seen: continue
    seen.add(u)
    print(st, m, u)
s.close()
