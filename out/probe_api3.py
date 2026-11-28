"""Перехват всех XHR при загрузке списка чатов."""
import sys
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
hits = []
def on_response(resp):
    try:
        rt = resp.request.resource_type
    except Exception:
        rt = ""
    if rt in ("xhr", "fetch") and "chatik" in resp.url:
        hits.append((resp.status, resp.request.method, resp.url[:220]))
page.on("response", on_response)
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(12000)
# проскроллим список чатов
page.evaluate("""() => {
  const c = document.querySelector('.magritte-scroll-container___QzFOQ_1-1-1.chats--Qp4QSAdHpHYY6FOm') || document.querySelector('[class*="chats"]');
  if (c) c.scrollTop = 99999;
}""")
page.wait_for_timeout(3000)
seen = set()
for st, m, u in hits:
    if u in seen: continue
    seen.add(u)
    print(st, m, u)
s.close()
