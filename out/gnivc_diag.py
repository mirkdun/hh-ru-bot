"""Диагностика: после ввода текста — состояние кнопки отправки и превью."""
import sys, json, time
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
btn.click(); page.wait_for_timeout(4000)

def state(tag):
    r = page.evaluate(r"""() => {
      const ta = document.querySelector('textarea[data-qa="text-input"]');
      const send = document.querySelector('button[data-qa="chatik-do-send-message"]');
      const prev = document.querySelector('[data-qa="chat-input-preview"]');
      return {
        taVal: ta ? ta.value.length : -1,
        taDisabled: ta ? ta.disabled : null,
        sendDisabled: send ? send.disabled : null,
        sendAria: send ? send.getAttribute('aria-label') : null,
        prevText: prev ? (prev.innerText||'').replace(/\s+/g,' ').slice(0,200) : null,
        prevVisible: prev ? prev.offsetHeight>0 : null,
      };
    }""")
    print(tag, json.dumps(r, ensure_ascii=False))

state("after-open")
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(300)
ta.fill("Диагностический текст письма.")
page.wait_for_timeout(1000)
state("after-fill")
# попробуем клик по превью
prev = page.query_selector('[data-qa="chat-input-preview"]')
if prev:
    prev.click(); page.wait_for_timeout(1000)
    state("after-prev-click")
    ta2 = page.query_selector('textarea[data-qa="text-input"]')
    if ta2:
        ta2.click(); page.wait_for_timeout(300)
        ta2.fill("Диагностический текст письма 2.")
        page.wait_for_timeout(1000)
        state("after-prev-fill")
s.close()
