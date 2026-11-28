"""Изучить DOM чата: какие data-qa у сообщений, контейнеры, время."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat/5807336603", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

d = page.evaluate(r"""
() => {
  const out = {qas: {}, containers: [], msgs: []};
  // все элементы с data-qa содержащим message
  const els = [...document.querySelectorAll('[data-qa*="message"]')];
  const qaCount = {};
  els.forEach(el => {
    const q = el.getAttribute('data-qa') || '?';
    qaCount[q] = (qaCount[q]||0)+1;
  });
  out.qas = qaCount;
  // контейнеры
  ['[data-qa="chat"]','[class*="chat"]','[class*="thread"]','[class*="messages"]','main','article'].forEach(sel => {
    const e = document.querySelector(sel);
    if (e) out.containers.push(sel + ' :: ' + (e.className||'').toString().slice(0,80));
  });
  // первые 15 message-элементов: data-qa, класс, текст
  els.slice(0, 20).forEach(el => {
    out.msgs.push({
      qa: el.getAttribute('data-qa'),
      cls: (el.className||'').toString().slice(0,100),
      txt: (el.innerText||'').replace(/\u00a0/g,' ').trim().replace(/\n+/g,' | ').slice(0,120),
      time: el.querySelector('time') ? el.querySelector('time').getAttribute('datetime') : null,
    });
  });
  return out;
}
""")
print(json.dumps(d, ensure_ascii=False, indent=1)[:4000])
s.close()
