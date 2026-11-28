#!/usr/bin/env python3
"""Свежий список чатов + проверка кнопки 'Добавить сопроводительное' для свежих откликов."""
import sys, json, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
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

now = datetime.now(timezone.utc)
cutoff = now - timedelta(hours=72)
recent = []
for cid, c in chats.items():
    if c.get("type") != "NEGOTIATION":
        continue
    ts = c.get("lastActivityTime") or ""
    try:
        dt = datetime.fromisoformat(ts)
    except Exception:
        continue
    if dt >= cutoff:
        vac = (c.get("resources", {}).get("VACANCY") or [None])[0]
        recent.append({"chatId": int(cid), "vacancyId": vac, "lastActivity": ts,
                       "preview": (c.get("lastMessage", {}) or {}).get("text", "")[:120]})

print("RECENT_NEGOTIATIONS", len(recent))
# сортировка по свежести
recent.sort(key=lambda x: x["lastActivity"], reverse=True)

results = []
for r in recent:
    cid = r["chatId"]
    try:
        page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(4500)
        try:
            b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
            if b: b.click(timeout=1200); page.wait_for_timeout(300)
        except Exception: pass
        info = page.evaluate("""() => {
          const btns=[...document.querySelectorAll('button[data-qa="chatik-chat-message-applicant-action"]')];
          return {nBtn: btns.length};
        }""")
        has = info.get("nBtn", 0) > 0
        r["hasAddLetterBtn"] = has
        results.append(r)
        print(("NO_LETTER" if has else "ok      "), cid, r["vacancyId"], r["lastActivity"][:16], flush=True)
    except Exception as e:
        r["error"] = str(e)[:120]
        results.append(r)
        print("ERR     ", cid, r["vacancyId"], str(e)[:80], flush=True)
    time.sleep(1.5)

json.dump(results, open("/home/ubuntu/hh_bot/out/scan_missing_letters.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
missing = [r for r in results if r.get("hasAddLetterBtn")]
print("MISSING", len(missing))
for m in missing:
    print(" -", m["chatId"], m["vacancyId"], m["lastActivity"])
s.close()
print("DONE")
