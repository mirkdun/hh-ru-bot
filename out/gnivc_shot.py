"""Скриншот чата ГНИВЦ после попытки добавления письма."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
s = HhSession(); page = s.page
page.goto("https://hh.ru/chat/5807603337", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.querySelector('button[data-qa="cookies-policy-informer-accept"]') if False else None
except Exception: pass
# клик по кнопке добавления
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
print("btn:", bool(btn))
if btn:
    btn.click(); page.wait_for_timeout(3000)
page.screenshot(path="/home/ubuntu/hh_bot/out/gnivc_state.png", full_page=False)
# состояние textarea
info = page.evaluate("""() => {
  const tas=[...document.querySelectorAll('textarea')].map(t=>({qa:t.getAttribute('data-qa'),ph:t.getAttribute('placeholder'),val:(t.value||'').length,vis:t.offsetHeight>0}));
  const btns=[...document.querySelectorAll('button')].map(b=>(b.innerText||'').trim()).filter(x=>/Сопровод|Отправ|Добавить/i.test(x));
  return {tas, btns: btns.slice(0,10)};
}""")
print(info)
s.close()
