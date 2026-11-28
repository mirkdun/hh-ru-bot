"""Полный дамп кнопок до/после открытия панели письма + ввод."""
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

def dump(tag):
    r = page.evaluate(r"""() => {
      return [...document.querySelectorAll('button')].filter(b=>{
        const r=b.getBoundingClientRect(); return r.height>0 && r.y>650;
      }).map(b=>({qa:b.getAttribute('data-qa'), aria:b.getAttribute('aria-label'), dis:b.disabled, txt:(b.innerText||'').trim().slice(0,30), y:Math.round(b.getBoundingClientRect().y), x:Math.round(b.getBoundingClientRect().x)}));
    }""")
    print("==",tag)
    for x in r: print("  ", json.dumps(x, ensure_ascii=False))

dump("before")
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
btn.click(); page.wait_for_timeout(4000)
dump("after-open")
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(300)
page.keyboard.type("Тест письма.", delay=10); page.wait_for_timeout(800)
dump("after-type")
s.close()
