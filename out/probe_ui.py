"""Скриншот чата + проверка сообщений после клика из списка."""
import sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
# идём в список чатов и кликаем по чату Лоция-ручной (5807336603)
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(6000)
page.screenshot(path="/home/ubuntu/hh_bot/out/chat_list.png", full_page=False)
# клик по ссылке чата
try:
    page.click('a[href*="/chat/5807336603"]', timeout=8000)
except Exception as e:
    print("click err", e)
page.wait_for_timeout(9000)
page.screenshot(path="/home/ubuntu/hh_bot/out/chat_open.png", full_page=False)
n = page.evaluate("""() => document.querySelectorAll('[data-qa^="chatik-chat-message-"]').length""")
print("MSG_ELEMENTS", n)
s.close()
