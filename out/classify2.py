"""Классификация чатов из all_chats_full.json (без повторного fetch)."""
import json, re

d = json.load(open("/home/ubuntu/hh_bot/out/all_chats_full.json"))
chats = d["chats"]; disp = d["disp"]
OWN_ID = "160893326"

def norm(t):
    return (t or "").replace("\u00a0", " ").replace("\n", " ").strip()

REJECT_PAT = [
    "не готовы пригласить", "закрыли эту позицию", "не готовы двигаться",
    "не сможем пригласить", "не рассматриваем", "не подходим", "к сожалению, сейчас мы не",
    "уже закрыли", "позиция закрыта", "не готовы предложить",
]
INFO_PAT = [
    "рассмотрим ваше резюме", "рассмотрим резюме", "взяли ваше резюме в работу",
    "спасибо за отклик", "спасибо за интерес", "интересное резюме",
    "ваши ответы отправлены", "передам резюме", "рассмотрит ваше резюме",
    "в случае положительного", "напишет в этом же чате", "мы свяжемся с вами",
    "передала резюме", "отправили резюме", "ваш отклик", "благодарим за ваш отклик",
    "спасибо! ваши ответы", "если ваш отклик его заинтересует",
]
Q_PAT = ["?", "хотел бы узнать", "расскажите", "планируете", "какой ", "какие ", "сколько",
         "есть ли", "ожидания", "опыт работы", "формат работы", "готовы ли", "рассматриваете",
         "удобно ли", "когда сможете", "на каком этапе"]

def classify(text):
    low = norm(text).lower()
    if any(k in low for k in REJECT_PAT): return "REJECT"
    if any(k in low for k in INFO_PAT): return "INFO"
    return "QUESTION"

rows = []
for cid, c in chats.items():
    lm = c.get("lastMessage") or {}
    pid = str(lm.get("participantId") or "")
    if pid == OWN_ID: continue
    text = lm.get("text") or ""
    if not norm(text): continue
    pd = lm.get("participantDisplay") or {}
    is_bot = pd.get("isBot", False)
    buttons = [b.get("text") for b in ((lm.get("actions") or {}).get("text_buttons") or [])]
    cls = classify(text)
    info = disp.get(cid, {})
    rows.append({
        "cid": cid, "title": info.get("title",""), "employer": info.get("subtitle",""),
        "who": "BOT" if is_bot else "EMP", "name": pd.get("name",""),
        "cls": cls, "text": norm(text)[:300], "buttons": buttons,
        "unread": c.get("unreadCount",0), "activity": c.get("lastActivityTime") or "",
        "vacancy": (c.get("resources",{}).get("VACANCY") or [None])[0],
    })

# actionable: QUESTION или есть кнопки (даже если INFO? нет — кнопки = вопрос)
act = [r for r in rows if r["cls"] == "QUESTION" or r["buttons"]]
act.sort(key=lambda r: r["activity"], reverse=True)
print("TOTAL_NONOWN", len(rows), "ACTIONABLE", len(act))
for r in act:
    who = r["who"]
    btn = (" BTNS=" + ",".join(r["buttons"])) if r["buttons"] else ""
    print(f'{r["cid"]} {who} {r["activity"][:10]} | {r["employer"][:18]} | {r["title"][:32]} | {r["text"][:130]}{btn}')
json.dump(rows, open("/home/ubuntu/hh_bot/out/chat_classified.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
