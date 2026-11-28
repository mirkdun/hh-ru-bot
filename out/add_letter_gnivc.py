"""Повторить добавление письма для ГНИВЦ (5807603337) с диагностикой."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CID = "5807603337"
VID = "139544165"
letter = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json"))[VID]
s = HhSession(); page = s.page
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(500)
except Exception: pass
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
print("btn:", bool(btn))
if btn:
    btn.click()
    page.wait_for_timeout(3500)
    # диагностика: что появилось
    diag = page.evaluate("""() => {
      const ta = document.querySelector('textarea[data-qa="text-input"]');
      const panel = [...document.querySelectorAll('div,section')].filter(e=>/Сопроводительное письмо/i.test(e.innerText||'') && (e.innerText||'').length<400).length;
      return {hasTa: !!ta, taPlaceholder: ta ? (ta.getAttribute('placeholder')||'') : null, panelHints: panel};
    }""")
    print("diag:", diag)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if ta:
        ta.click(timeout=8000); page.wait_for_timeout(400)
        ta.fill(letter); page.wait_for_timeout(600)
        val = page.evaluate("() => { const t=document.querySelector('textarea[data-qa=\\'text-input\\']'); return t ? t.value.length : -1; }")
        print("filled len:", val)
        ta.press("Enter"); page.wait_for_timeout(5000)
        r = page.evaluate("""() => {
          const txt = (document.body.innerText||'').replace(/\\u00a0/g,' ');
          const btnGone = ![...document.querySelectorAll('button')].some(b=>/Добавить сопроводительное/i.test(b.innerText||''));
          const hasLetter = txt.includes('Елагин, +7 993 535-82-20');
          const hasGnivc = txt.includes('АИС Налог');
          return {btnGone, hasLetter, hasGnivc};
        }""")
        print("check:", r)
        json.dump({"status": "ok" if r.get("btnGone") else "uncertain", "check": r}, open("/home/ubuntu/hh_bot/out/gnivc_letter_result.json","w"), ensure_ascii=False)
s.close()
