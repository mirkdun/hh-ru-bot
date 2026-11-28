"""ГНИВЦ: вставить письмо через keyboard.insert_text (Unicode)."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
CID = "5807603337"; VID = "139544165"
letter = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json"))[VID]
s = HhSession(); page = s.page
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(400)
except Exception: pass
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
btn.click(); page.wait_for_timeout(4000)
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(500)
page.keyboard.insert_text(letter)
page.wait_for_timeout(1200)
state = page.evaluate("""() => {
  const ta=document.querySelector('textarea[data-qa="text-input"]');
  const send=document.querySelector('button[data-qa="chatik-do-send-message"]');
  const prev=document.querySelector('[data-qa="chat-input-preview"]');
  return {len: ta?ta.value.length:-1, head: ta?ta.value.slice(0,40):'', sendDis: send?send.disabled:null, prev: prev?(prev.innerText||'').replace(/\\s+/g,' ').slice(0,120):null};
}""")
print(json.dumps(state, ensure_ascii=False))
s.close()
