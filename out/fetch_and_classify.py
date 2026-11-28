"""Собрать чаты + display info, классифицировать неотвеченные вопросы."""
import sys, json, time, re
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

BASE = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
all_chats = {}
disp = {}
cursor = None
for page_num in range(25):
    url = BASE + (f"&from={cursor}" if cursor else "")
    resp = s.context.request.get(url, headers={"Accept": "application/json"})
    if resp.status != 200:
        print("ERR", resp.status); break
    body = resp.json()
    chats = body.get("chats", {})
    items = chats.get("items", [])
    for c in items:
        all_chats[str(c["id"])] = c
    # display info
    di = body.get("chatsDisplayInfo", {})
    disp.update(di)
    cursor = chats.get("nextFrom")
    if not cursor or not items:
        break
    time.sleep(0.3)

print("CHATS", len(all_chats), "DISP", len(disp))
json.dump({"chats": all_chats, "disp": disp}, open("/home/ubuntu/hh_bot/out/all_chats_full.json", "w", encoding="utf-8"), ensure_ascii=False)
s.close()

# классификация
OWN_ID = "160893326"
REJECT = ["не готовы пригласить", "закрыли эту позицию", "не готовы двигаться", "не сможем пригласить", "к сожалению, сейчас мы не"]
ACK = ["рассмотрим ваше резюме", "рассмотрим резюме", "взяли ваше резюме в работу", "спасибо за отклик", "спасибо за интерес", "интересное резюме", "в случае положительного"]

def classify(text):
    low = text.lower()
    if any(k in low for k in REJECT): return "REJECT"
    if any(k in low for k in ACK): return "ACK"
    return "OTHER"

rows = []
for cid, c in all_chats.items():
    lm = c.get("lastMessage") or {}
    pid = str(lm.get("participantId") or "")
    own = pid == OWN_ID
    if own: continue
    text = lm.get("text") or ""
    if not text.strip(): continue
    is_bot = (lm.get("participantDisplay") or {}).get("is_bot", False) or (lm.get("participantDisplay") or {}).get("isBot", False)
    name = (lm.get("participantDisplay") or {}).get("name", "")
    buttons = [b.get("text") for b in ((lm.get("actions") or {}).get("text_buttons") or [])]
    cls = classify(text)
    info = disp.get(cid, {})
    rows.append({
        "cid": cid,
        "title": info.get("title", ""),
        "employer": info.get("subtitle", ""),
        "who": "BOT" if is_bot else "EMP",
        "name": name,
        "cls": cls,
        "text": text.replace("\n", " ")[:250],
        "buttons": buttons,
        "unread": c.get("unreadCount", 0),
        "activity": c.get("lastActivityTime") or "",
    })

# actionable: OTHER (не reject/ack) или есть кнопки
act = [r for r in rows if r["cls"] == "OTHER" or r["buttons"]]
act.sort(key=lambda r: r["activity"], reverse=True)
print("\n=== ACTIONABLE (вопросы) ===", len(act))
for r in act[:60]:
    print(f'{r["cid"]} {r["who"]} {r["activity"][:10]} | {r["employer"][:20]} | {r["title"][:35]} | {r["text"][:120]}')
    if r["buttons"]: print("   BTNS:", r["buttons"])
json.dump(rows, open("/home/ubuntu/hh_bot/out/chat_classified.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
