"""Изучить DOM чата: поле ввода, кнопки быстрого ответа."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CID = sys.argv[1] if len(sys.argv) > 1 else "5807403849"
s = HhSession()
page = s.page
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(9000)

d = page.evaluate(r"""
() => {
  const out = {};
  // textarea / input
  out.inputs = [...document.querySelectorAll('textarea, input[type="text"], [contenteditable="true"]')].map(el => ({
    tag: el.tagName, qa: el.getAttribute('data-qa'), cls: (el.className||'').toString().slice(0,60),
    ph: el.getAttribute('placeholder') || ''
  }));
  // кнопки
  out.buttons = [...document.querySelectorAll('button')].map(el => ({
    qa: el.getAttribute('data-qa'), cls: (el.className||'').toString().slice(0,50),
    txt: (el.innerText||'').trim().slice(0,60), aria: el.getAttribute('aria-label')||''
  })).filter(b => b.txt || b.qa || b.aria).slice(0, 40);
  // элементы с text_buttons (чипы)
  out.chips = [...document.querySelectorAll('[data-qa*="quick"], [class*="quick"], [class*="chip"], [class*="button"]')].slice(0,30).map(el => ({
    qa: el.getAttribute('data-qa'), cls: (el.className||'').toString().slice(0,60), txt: (el.innerText||'').trim().slice(0,50)
  }));
  return out;
}
""")
print(json.dumps(d, ensure_ascii=False, indent=1)[:5000])
s.close()
