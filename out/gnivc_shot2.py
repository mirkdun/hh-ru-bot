"""Скриншот состояния ввода ГНИВЦ."""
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
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(300)
page.keyboard.type("Тест.", delay=10); page.wait_for_timeout(600)
page.screenshot(path="/home/ubuntu/hh_bot/out/gnivc_disabled.png")
# проверим disabled атрибуты textarea и обёртки
r = page.evaluate("""() => {
  const ta = document.querySelector('textarea[data-qa="text-input"]');
  let n = ta, chain=[];
  for (let i=0;i<6 && n;i++){ chain.push({tag:n.tagName, qa:n.getAttribute && n.getAttribute('data-qa'), dis:n.disabled, ariaDis:n.getAttribute && n.getAttribute('aria-disabled'), cls:(n.className||'').toString().slice(0,50)}); n=n.parentElement; }
  return chain;
}""")
print(json.dumps(r, ensure_ascii=False, indent=1))
s.close()
