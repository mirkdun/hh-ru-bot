#!/usr/bin/env python3
"""Проверить и при необходимости добавить сопроводительные письма к откликам прогона 2026-11-22."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

VIDS = ["138749333", "139530803", "138440441", "137872052"]
letters = {str(x["id"]): x.get("letter", "") for x in json.load(open("/home/ubuntu/hh_bot/out/approved_run3.json", encoding="utf-8"))}

s = HhSession(); page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

BASE = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
chats = {}
cursor = None
for _ in range(8):
    url = BASE + (f"&from={cursor}" if cursor else "")
    resp = s.context.request.get(url, headers={"Accept": "application/json"})
    if resp.status != 200:
        break
    body = resp.json().get("chats", {})
    items = body.get("items", [])
    for c in items:
        chats[str(c["id"])] = c
    cursor = body.get("nextFrom")
    if not cursor or not items:
        break
    time.sleep(0.4)

vac2chat = {}
for cid, c in chats.items():
    if c.get("type") != "NEGOTIATION":
        continue
    vac = (c.get("resources", {}).get("VACANCY") or [None])[0]
    if vac and str(vac) in VIDS:
        vac2chat[str(vac)] = int(cid)
print("MAP", vac2chat, flush=True)

def check_and_send(vid):
    cid = vac2chat.get(vid)
    if not cid:
        return {"status": "no_chat"}
    letter = letters.get(vid, "")
    page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(6000)
    try:
        b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
        if b: b.click(timeout=1500); page.wait_for_timeout(400)
    except Exception: pass
    btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
    if not btn:
        return {"status": "has_letter"}
    if not letter:
        return {"status": "no_letter_text"}
    btn.click()
    page.wait_for_timeout(3000)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if not ta:
        return {"status": "no_textarea"}
    ta.click(timeout=8000)
    page.wait_for_timeout(300)
    ta.fill(letter)
    page.wait_for_timeout(500)
    ta.press("Enter")
    page.wait_for_timeout(4000)
    r = page.evaluate("""() => {
      const txt = (document.body.innerText||'').replace(/\\u00a0/g,' ');
      const btnGone = ![...document.querySelectorAll('button')].some(b=>/Добавить сопроводительное/i.test(b.innerText||''));
      const hasLetter = txt.includes('Елагин, +7 993 535-82-20');
      return {btnGone, hasLetter};
    }""")
    if r.get("btnGone") and r.get("hasLetter"):
        return {"status": "ok", "chatId": cid}
    return {"status": "uncertain", "chatId": cid, "check": r}

results = {}
for vid in VIDS:
    try:
        res = check_and_send(vid)
    except Exception as e:
        res = {"status": "error", "detail": str(e)[:200]}
    results[vid] = res
    print(vid, "->", res, flush=True)
    time.sleep(3)

json.dump(results, open("/home/ubuntu/hh_bot/out/check_letters_run3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ALL DONE", flush=True)
s.close()
