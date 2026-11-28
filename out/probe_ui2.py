"""Открыть чат кликом из списка и сделать скриншот + посчитать сообщения."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CID = sys.argv[1] if len(sys.argv) > 1 else "5807336603"
s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(7000)
# клик по элементу чата
sel = f'[data-qa="chatik-open-chat-{CID}"], [data-qa="chatik-select-chat-{CID}"]'
try:
    page.click(sel, timeout=10000)
    print("clicked")
except Exception as e:
    print("click err:", str(e)[:200])
page.wait_for_timeout(9000)
page.screenshot(path=f"/home/ubuntu/hh_bot/out/chat_{CID}.png", full_page=False)
n = page.evaluate("""() => {
  const els = [...document.querySelectorAll('[data-qa^="chatik-chat-message-"]')];
  return els.filter(e => /^chatik-chat-message-\\d+$/.test(e.getAttribute('data-qa'))).length;
}""")
print("MSG_COUNT", n)
# скролл контейнера сообщений вверх
d = page.evaluate(r"""
() => {
  const c = document.querySelector('.chat-messages [class*="scroll"], .messages [class*="scroll"]');
  return c ? {cls: (c.className||'').toString().slice(0,80), sh: c.scrollHeight, ch: c.clientHeight} : null;
}
""")
print("SCROLL", d)
s.close()
