"""Тест: активна ли кнопка отправки при вводе в обычном чате (Лоция)."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
s = HhSession(); page = s.page
page.goto("https://hh.ru/chat/5807336832", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(400)
except Exception: pass
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(400)
ta.fill("Тестовый ввод.")
page.wait_for_timeout(1000)
r = page.evaluate("""() => {
  const send=document.querySelector('button[data-qa="chatik-do-send-message"]');
  const ta=document.querySelector('textarea[data-qa="text-input"]');
  return {sendDis: send?send.disabled:null, len: ta?ta.value.length:-1};
}""")
print(json.dumps(r, ensure_ascii=False))
# очистить поле
ta.fill("")
s.close()
