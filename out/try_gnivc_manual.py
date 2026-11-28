#!/usr/bin/env python3
"""Одна попытка добавить письмо в чат ГНИВЦ через UI, даже если chatik writePossibility заблокирован."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

letter = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json", encoding="utf-8"))["139544165"]
s = HhSession(); page = s.page
CID = "5807603337"
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(6000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=1200); page.wait_for_timeout(400)
except Exception: pass

btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
print("btn:", bool(btn))
if btn:
    btn.click()
    page.wait_for_timeout(3000)
# состояние textarea
ta = page.query_selector('textarea[data-qa="text-input"]')
print("ta:", bool(ta))
state = None
if ta:
    state = page.evaluate("""() => {
      const ta = document.querySelector('textarea[data-qa="text-input"]');
      if (!ta) return null;
      return {disabled: ta.disabled, readOnly: ta.readOnly, visible: !!(ta.offsetWidth||ta.offsetHeight)};
    }""")
print("ta_state:", state)
result = {"btn": bool(btn), "ta": bool(ta), "ta_state": state}
if ta and state and not state.get("disabled") and not state.get("readOnly"):
    ta.click(timeout=8000); page.wait_for_timeout(300)
    ta.fill(letter); page.wait_for_timeout(500)
    ta.press("Enter"); page.wait_for_timeout(5000)
    chk = page.evaluate("""() => {
      const txt=(document.body.innerText||'').replace(/\\u00a0/g,' ');
      return {hasLetter: txt.includes('АИС Налог'), btnGone: ![...document.querySelectorAll('button')].some(b=>/Добавить сопроводительное/i.test(b.innerText||''))};
    }""")
    result["after"] = chk
    print("after:", chk)
else:
    print("TEXTAREA NOT EDITABLE — locked")
json.dump(result, open("/home/ubuntu/hh_bot/out/gnivc_manual_try.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
s.close()
print("DONE")
