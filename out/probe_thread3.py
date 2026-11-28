"""Проба треда v3: ждём загрузки, скроллим правильный контейнер."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat/5807336603", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(10000)

# найти скролл-контейнер сообщений и скроллить вниз
d = page.evaluate(r"""
() => {
  const res = {containers: [], msgsBefore: document.querySelectorAll('[data-qa^="chatik-chat-message-"]').length};
  const els = [...document.querySelectorAll('div')].filter(el => el.scrollHeight > el.clientHeight + 50);
  els.forEach(el => {
    const hasMsg = el.querySelector('[data-qa^="chatik-chat-message-"]');
    res.containers.push({
      cls: (el.className||'').toString().slice(0,70),
      sh: el.scrollHeight, ch: el.clientHeight,
      hasMsg: !!hasMsg,
      qa: el.getAttribute('data-qa') || ''
    });
  });
  return res;
}
""")
print(json.dumps(d, ensure_ascii=False, indent=1))

# скролл: все контейнеры с сообщениями -> scrollTop = scrollHeight (вниз)
page.evaluate(r"""
() => {
  const els = [...document.querySelectorAll('div')].filter(el => el.scrollHeight > el.clientHeight + 50);
  els.forEach(el => { if (el.querySelector('[data-qa^="chatik-chat-message-"]')) el.scrollTop = el.scrollHeight; });
}
""")
page.wait_for_timeout(3000)

# теперь вверх для подгрузки старых
d2 = page.evaluate(r"""
() => {
  const els = [...document.querySelectorAll('div')].filter(el => el.scrollHeight > el.clientHeight + 50 && el.querySelector('[data-qa^="chatik-chat-message-"]'));
  const c = els[0];
  if (c) c.scrollTop = 0;
  return {found: !!c, cls: c ? (c.className||'').toString().slice(0,80) : null};
}
""")
print("SCROLL_CONTAINER", json.dumps(d2, ensure_ascii=False))
page.wait_for_timeout(3000)

d3 = page.evaluate(r"""
() => {
  const els = [...document.querySelectorAll('[data-qa^="chatik-chat-message-"]')];
  const msgs = els.filter(el => /^chatik-chat-message-\d+$/.test(el.getAttribute('data-qa'))).map(el => {
    const cls = (el.className||'').toString();
    const txt = (el.innerText||'').replace(/\u00a0/g,' ').trim().replace(/\n+/g,' | ').slice(0,200);
    return {own: /outgoing|own|mine/i.test(cls), txt};
  }).filter(m => m.txt);
  const uniq = [];
  for (const m of msgs) { if (!uniq.length || uniq[uniq.length-1].txt !== m.txt) uniq.push(m); }
  return {n: uniq.length, msgs: uniq};
}
""")
print("N =", d3["n"])
for m in d3["msgs"]:
    print(("OWN " if m["own"] else "    "), "|", m["txt"][:180])
s.close()
