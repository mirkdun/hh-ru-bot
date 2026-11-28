#!/usr/bin/env python3
"""Полный скан всех чатов-переговоров: у каких откликов нет сопроводительного письма."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

BASE = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
chats = {}
cursor = None
for _ in range(25):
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
    time.sleep(0.2)

negs = []
for cid, c in chats.items():
    if c.get("type") != "NEGOTIATION":
        continue
    vac = (c.get("resources", {}).get("VACANCY") or [None])[0]
    negs.append({
        "chatId": int(cid),
        "vacancyId": vac,
        "lastActivity": c.get("lastActivityTime") or "",
        "preview": ((c.get("lastMessage") or {}).get("text") or "")[:100],
    })
negs.sort(key=lambda x: x["lastActivity"], reverse=True)
print("NEGOTIATION_CHATS", len(negs), flush=True)

results = []
for i, r in enumerate(negs, 1):
    cid = r["chatId"]
    try:
        page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(4500)
        try:
            b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
            if b: b.click(timeout=1200); page.wait_for_timeout(300)
        except Exception:
            pass
        has_btn = bool(page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]'))
        r["missing_letter"] = has_btn
        r["checked"] = True
    except Exception as e:
        r["missing_letter"] = None
        r["error"] = str(e)[:120]
    results.append(r)
    if i % 10 == 0:
        print(f"checked {i}/{len(negs)}", flush=True)
    time.sleep(0.5)

missing = [r for r in results if r.get("missing_letter")]
print("MISSING", len(missing), flush=True)
for r in missing:
    print("MISS", r["vacancyId"], r["chatId"], r["lastActivity"], r["preview"][:60], flush=True)
json.dump(results, open("/home/ubuntu/hh_bot/out/scan_all_letters.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ALL DONE", flush=True)
s.close()
