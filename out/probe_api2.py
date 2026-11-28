"""Перехват XHR/fetch запросов при открытии чата."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CID = sys.argv[1] if len(sys.argv) > 1 else "5807336603"
s = HhSession()
page = s.page

hits = []
def on_response(resp):
    try:
        rt = resp.request.resource_type
    except Exception:
        rt = ""
    if rt in ("xhr", "fetch"):
        hits.append((resp.status, resp.request.method, resp.url[:200]))
page.on("response", on_response)

page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(14000)
seen = set()
for st, m, u in hits:
    key = (m, u)
    if key in seen: continue
    seen.add(key)
    print(st, m, u)
s.close()
