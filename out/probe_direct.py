"""Прямая навигация на чат + скриншот + консоль + сетевые запросы."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CID = sys.argv[1] if len(sys.argv) > 1 else "5807336603"
s = HhSession()
page = s.page

responses = []
def on_response(resp):
    u = resp.url
    if "/chat" in u or "message" in u or "vacancy" in u:
        responses.append((resp.status, u[:150]))
page.on("response", on_response)

page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(12000)
page.screenshot(path=f"/home/ubuntu/hh_bot/out/direct_{CID}.png", full_page=False)
n = page.evaluate("""() => [...document.querySelectorAll('[data-qa^="chatik-chat-message-"]')].filter(e => /^chatik-chat-message-\\d+$/.test(e.getAttribute('data-qa'))).length""")
print("MSG_COUNT", n)
print("URL", page.url)
for st, u in responses[:30]:
    print(st, u)
s.close()
