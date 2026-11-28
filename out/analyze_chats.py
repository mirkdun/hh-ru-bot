"""Анализ чатов: кто последний писал, есть ли неотвеченные вопросы."""
import json
from collections import Counter

d = json.load(open("/home/ubuntu/hh_bot/out/all_chats_api.json"))
chats = d["chats"]
print("TOTAL", len(chats))

OWN_ID = "160893326"
rows = []
for cid, c in chats.items():
    lm = c.get("lastMessage") or {}
    pid = str(lm.get("participantId") or "")
    own = pid == OWN_ID
    is_bot = (lm.get("participantDisplay") or {}).get("isBot", False)
    name = (lm.get("participantDisplay") or {}).get("name", "")
    text = (lm.get("text") or "").replace("\n", " ")[:160]
    buttons = []
    acts = lm.get("actions") or {}
    if acts.get("text_buttons"):
        buttons = [b.get("text") for b in acts["text_buttons"]]
    rows.append({
        "cid": cid,
        "own": own,
        "is_bot": is_bot,
        "name": name,
        "text": text,
        "buttons": buttons,
        "unread": c.get("unreadCount", 0),
        "activity": c.get("lastActivityTime") or "",
        "vacancy": (c.get("resources", {}).get("VACANCY") or [None])[0],
    })

# сортировка по активности
rows.sort(key=lambda r: r["activity"], reverse=True)
print("\n=== ПОСЛЕДНИЕ 40 ЧАТОВ ===")
for r in rows[:40]:
    who = "OWN" if r["own"] else ("BOT" if r["is_bot"] else "EMP")
    print(f'{r["cid"]} {who:4} unread={r["unread"]} {r["activity"][:16]} | {r["text"][:110]}')

# сколько чатов где последний не-own
need = [r for r in rows if not r["own"]]
print("\nNON_OWN_LAST", len(need))
json.dump(rows, open("/home/ubuntu/hh_bot/out/chat_rows.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
