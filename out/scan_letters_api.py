#!/usr/bin/env python3
"""Скан всех NEGOTIATION-чатов через chatik API: есть ли у отклика сопроводительное письмо (RESPONSE_LETTER)."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
if not s.is_logged_in():
    print("NOT LOGGED IN"); raise SystemExit(1)

# 1. все чаты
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
    negs.append({"chatId": int(cid), "vacancyId": vac,
                 "lastActivity": c.get("lastActivityTime") or "",
                 "preview": ((c.get("lastMessage") or {}).get("text") or "")[:80]})
print("NEGOTIATION_CHATS", len(negs), flush=True)

OWN = "160893326"
results = []
for i, r in enumerate(negs, 1):
    cid = r["chatId"]
    try:
        resp = s.context.request.get(
            f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false",
            headers={"Accept": "application/json"})
        if resp.status != 200:
            r["error"] = f"http {resp.status}"
            results.append(r); continue
        d = resp.json()
        msgs = (((d.get("chat") or {}).get("messages") or {}).get("items")) or []
        has_letter = False
        response_seen = False
        for m in msgs[:15]:
            res = m.get("resources") or {}
            if "RESPONSE_LETTER" in res:
                has_letter = True
            if "response" in (res.get("UNKNOWN") or []):
                response_seen = True
        r["has_letter"] = has_letter
        r["response_seen"] = response_seen
        r["n_msgs"] = len(msgs)
    except Exception as e:
        r["error"] = str(e)[:120]
    results.append(r)
    if i % 50 == 0:
        print(f"checked {i}/{len(negs)}", flush=True)
    time.sleep(0.15)

missing = [r for r in results if r.get("response_seen") and r.get("has_letter") is False]
print("MISSING_LETTER", len(missing), flush=True)
for r in sorted(missing, key=lambda x: x["lastActivity"], reverse=True):
    print("MISS", r["vacancyId"], r["chatId"], r["lastActivity"][:16], r["preview"][:50], flush=True)
json.dump(results, open("/home/ubuntu/hh_bot/out/scan_letters_api.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ALL DONE", flush=True)
s.close()
