"""Проба треда: скролл контейнера сообщений, подсчёт элементов."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat/5807336603", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(6000)

# скролл контейнера сообщений вверх несколько раз для подгрузки
for i in range(4):
    page.evaluate(r"""
    () => {
      const els = [...document.querySelectorAll('div')].filter(el => el.scrollHeight > el.clientHeight + 100);
      // контейнер сообщений — тот, что содержит message-элементы
      const msgContainer = els.find(el => el.querySelector('[data-qa^="chatik-chat-message-"], [data-qa="chat-bubble-message"]'));
      if (msgContainer) msgContainer.scrollTop = 0;
    }
    """)
    page.wait_for_timeout(1500)

d = page.evaluate(r"""
() => {
  const counts = {};
  document.querySelectorAll('[data-qa]').forEach(el => {
    const q = el.getAttribute('data-qa');
    if (/message|chatik|bubble/i.test(q)) counts[q] = (counts[q]||0)+1;
  });
  return counts;
}
""")
print(json.dumps(d, ensure_ascii=False, indent=1))
s.close()
