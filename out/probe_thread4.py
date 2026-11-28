"""Дамп всех chatik-chat-message элементов с полным текстом."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat/5807336603", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(10000)

d = page.evaluate(r"""
() => {
  const els = [...document.querySelectorAll('[data-qa^="chatik-chat-message"]')];
  return els.map(el => ({
    qa: el.getAttribute('data-qa'),
    cls: (el.className||'').toString().slice(0,120),
    txt: (el.innerText||'').replace(/\u00a0/g,' ').trim().replace(/\n+/g,' | ').slice(0,300)
  }));
}
""")
print("COUNT", len(d))
for m in d:
    print("-"*80)
    print("QA:", m["qa"])
    print("CLS:", m["cls"])
    print("TXT:", m["txt"])
s.close()
