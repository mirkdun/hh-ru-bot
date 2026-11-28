"""Найти контейнер треда и его скролл, подгрузить сообщения."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat/5807336603", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(8000)

# родительская цепочка сообщения
d = page.evaluate(r"""
() => {
  const msg = document.querySelector('[data-qa^="chatik-chat-message-\\d"]');
  if (!msg) return {err: 'no msg'};
  const chain = [];
  let el = msg;
  for (let i = 0; i < 12 && el; i++) {
    chain.push({
      tag: el.tagName,
      cls: (el.className||'').toString().slice(0,90),
      qa: el.getAttribute('data-qa') || '',
      sh: el.scrollHeight, ch: el.clientHeight,
      scrollable: el.scrollHeight > el.clientHeight + 30
    });
    el = el.parentElement;
  }
  return {chain};
}
""")
print(json.dumps(d, ensure_ascii=False, indent=1))
s.close()
