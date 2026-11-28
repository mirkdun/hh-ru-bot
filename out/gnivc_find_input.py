"""Найти ВСЕ возможные поля ввода, включая contenteditable/role=textbox, в панели письма."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
CID = "5807603337"
s = HhSession(); page = s.page
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(400)
except Exception: pass
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
btn.click(); page.wait_for_timeout(3500)
info = page.evaluate(r"""() => {
  const cands = [];
  document.querySelectorAll('*').forEach(el => {
    const ce = el.getAttribute && el.getAttribute('contenteditable');
    const role = el.getAttribute && el.getAttribute('role');
    const cls = (el.className && el.className.baseVal !== undefined) ? el.className.baseVal : (el.className||'');
    const clsStr = typeof cls === 'string' ? cls : '';
    const r = el.getBoundingClientRect();
    if ((ce !== null && ce !== 'false') || role === 'textbox' || /preview|letter|cover|сопровод/i.test(clsStr)) {
      if (r.height > 0 && r.width > 0) {
        cands.push({tag: el.tagName, ce, role, cls: clsStr.slice(0,90), ph: el.getAttribute('placeholder'), qa: el.getAttribute('data-qa'), y: Math.round(r.y), h: Math.round(r.height), w: Math.round(r.width)});
      }
    }
  });
  return cands.slice(0, 30);
}""")
print(json.dumps(info, ensure_ascii=False, indent=1))
s.close()
