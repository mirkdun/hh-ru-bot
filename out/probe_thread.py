"""Проверка правильного селектора сообщений чата."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat/5807336603", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

d = page.evaluate(r"""
() => {
  const els = [...document.querySelectorAll('[data-qa^="chatik-chat-message-"]')];
  // только верхнеуровневые (не bubble/text)
  const top = els.filter(el => !el.closest('[data-qa^="chatik-chat-message-"]') || el.parentElement.closest('[data-qa^="chatik-chat-message-"]') === null);
  const msgs = top.map(el => {
    const cls = (el.className||'').toString();
    const bubble = el.querySelector('[class*="magritte-"]');
    const bcls = bubble ? (bubble.className||'').toString() : '';
    const own = /outgoing|own|mine/i.test(cls + ' ' + bcls);
    const txt = (el.innerText||'').replace(/\u00a0/g,' ').trim().replace(/\n+/g,' | ').slice(0,250);
    return {own, qa: el.getAttribute('data-qa'), cls: cls.slice(0,60), bcls: bcls.slice(0,100), txt};
  }).filter(m => m.txt);
  // дедуп
  const uniq = [];
  for (const m of msgs) { if (!uniq.length || uniq[uniq.length-1].txt !== m.txt) uniq.push(m); }
  return {n: uniq.length, msgs: uniq};
}
""")
print("N =", d["n"])
for m in d["msgs"]:
    print(("OWN " if m["own"] else "    "), "|", m["txt"][:200])
s.close()
