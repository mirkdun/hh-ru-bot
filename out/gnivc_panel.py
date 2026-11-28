"""Найти поле ввода в панели сопроводительного письма."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
s = HhSession(); page = s.page
page.goto("https://hh.ru/chat/5807603337", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(400)
except Exception: pass
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
btn.click(); page.wait_for_timeout(3000)
info = page.evaluate(r"""() => {
  const res = [];
  // все textarea, input, contenteditable
  document.querySelectorAll('textarea, input, [contenteditable="true"]').forEach(el => {
    const r = el.getBoundingClientRect();
    res.push({tag: el.tagName, qa: el.getAttribute('data-qa'), ph: el.getAttribute('placeholder'), ce: el.getAttribute('contenteditable'), cls: (el.className||'').toString().slice(0,80), y: Math.round(r.y), h: Math.round(r.height), vis: r.height>0});
  });
  // найти элемент с текстом-плейсхолдером
  const all = [...document.querySelectorAll('*')].filter(e => e.children.length===0 && /Введите текст сопроводительного письма/.test(e.textContent||''));
  const ph = all.map(e => ({tag:e.tagName, qa:e.getAttribute('data-qa'), cls:(e.className||'').toString().slice(0,100), parentQa: e.parentElement && e.parentElement.getAttribute('data-qa')}));
  return {fields: res, phEls: ph.slice(0,5)};
}""")
print(json.dumps(info, ensure_ascii=False, indent=1) if (json:=__import__('json')) else info)
s.close()
