"""Открыть панель письма ГНИВЦ, набрать текст, снять скриншот и перечислить кнопки рядом."""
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
btn.click(); page.wait_for_timeout(3000)
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(400)
page.keyboard.type("Тестовое сопроводительное письмо для проверки отправки.", delay=10)
page.wait_for_timeout(800)
page.screenshot(path="/home/ubuntu/hh_bot/out/gnivc_typed.png")
info = page.evaluate(r"""() => {
  const ta = document.querySelector('textarea[data-qa="text-input"]');
  // кнопки внизу страницы / рядом с textarea
  const btns = [...document.querySelectorAll('button')].filter(b => {
    const r = b.getBoundingClientRect();
    return r.height>0 && r.y > 600;
  }).map(b => ({qa: b.getAttribute('data-qa'), txt: (b.innerText||'').trim().slice(0,40), aria: b.getAttribute('aria-label'), cls:(b.className||'').toString().slice(0,60), y: Math.round(b.getBoundingClientRect().y)}));
  return {taVal: ta ? ta.value.length : -1, taPh: ta ? ta.getAttribute('placeholder') : null, btns};
}""")
print(json.dumps(info, ensure_ascii=False, indent=1))
s.close()
