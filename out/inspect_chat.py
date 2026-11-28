"""Детальный дамп чата: все сообщения с own-флагом, классом, временем."""
import json, sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

IDS = sys.argv[1:]
s = HhSession()
page = s.page

DUMP_JS = r"""
() => {
  const msgs = [...document.querySelectorAll('[data-qa*="message"]')].map(el => {
    const cls = (el.className||'').toString();
    const own = /own|mine|outgoing|self/i.test(cls);
    const txt = (el.innerText||'').replace(/\u00a0/g,' ').trim().replace(/\n+/g,' | ').slice(0,300);
    return txt ? {own, cls: cls.slice(0,120), txt} : null;
  }).filter(Boolean);
  // дедуп
  const uniq = [];
  for (const m of msgs) { if (!uniq.length || uniq[uniq.length-1].txt !== m.txt) uniq.push(m); }
  return {url: location.href, title: document.title, n: uniq.length, msgs: uniq};
}
"""

for cid in IDS:
    page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=25000)
    page.wait_for_timeout(3500)
    d = page.evaluate(DUMP_JS)
    print("="*100)
    print("CHAT", cid, "|", d.get("title"), "| n=", d.get("n"))
    for m in d.get("msgs", []):
        print(("OWN " if m["own"] else "    "), "|", m["txt"][:220])
    print()
    time.sleep(1)
s.close()
