"""Финальный список актуальных неотвеченных вопросов (по creationTime lastMessage)."""
import json
from datetime import datetime, timezone, timedelta

d = json.load(open("/home/ubuntu/hh_bot/out/all_chats_full.json"))
chats = d["chats"]; disp = d["disp"]
OWN_ID = "160893326"

def norm(t): return (t or "").replace("\u00a0"," ").replace("\n"," ").strip()
REJECT = ["не готовы пригласить","закрыли эту позицию","не готовы двигаться","не сможем пригласить",
          "не рассматриваем","не подходим","не можем пригласить","к сожалению, сейчас мы не","уже закрыли",
          "позиция закрыта","not ready to invite","we are not ready","unfortunately, we are not"]
INFO = ["рассмотрим ваше резюме","рассмотрим резюме","взяли ваше резюме в работу","спасибо за отклик",
        "спасибо за интерес","интересное резюме","ваши ответы отправлены","передам резюме","рассмотрит ваше резюме",
        "в случае положительного","напишет в этом же чате","мы свяжемся с вами","передала резюме",
        "отправили резюме","ваш отклик","благодарим за ваш отклик","спасибо! ваши ответы",
        "если ваш отклик его заинтересует","остаемся на связи","вакансия не прошла проверку",
        "работодатель заблокирован","отдел рекрутинга занимается поиском"]
Q = ["?","хотел бы узнать","расскажите","планируете","какой ","какие ","сколько","есть ли","ожидания",
     "опыт работы","формат работы","готовы ли","рассматриваете","удобно ли","когда сможете","на каком этапе",
     "интересно это направление","отслеживаете этот чат"]

def cls(t):
    low = norm(t).lower()
    if any(k in low for k in REJECT): return "REJECT"
    if any(k in low for k in INFO): return "INFO"
    return "QUESTION"

now = datetime.now(timezone.utc)
cutoff = now - timedelta(days=4)
rows = []
for cid, c in chats.items():
    lm = c.get("lastMessage") or {}
    pid = str(lm.get("participantId") or "")
    if pid == OWN_ID: continue
    text = lm.get("text") or ""
    if not norm(text): continue
    ct = lm.get("creationTime")
    try:
        dt = datetime.fromisoformat(ct.replace("Z","+00:00"))
    except Exception:
        dt = None
    if dt and dt < cutoff: continue  # только свежие
    pd = lm.get("participantDisplay") or {}
    is_bot = pd.get("isBot", False)
    buttons = [b.get("text") for b in ((lm.get("actions") or {}).get("text_buttons") or [])]
    c_ = cls(text)
    if c_ != "QUESTION" and not buttons: continue
    info = disp.get(cid, {})
    rows.append({
        "cid": cid, "title": info.get("title",""), "employer": info.get("subtitle",""),
        "who": "BOT" if is_bot else "EMP", "name": pd.get("name",""),
        "text": norm(text)[:300], "buttons": buttons,
        "creation": ct, "vacancy": (c.get("resources",{}).get("VACANCY") or [None])[0],
    })
rows.sort(key=lambda r: r["creation"] or "", reverse=True)
print("ACTIONABLE_FRESH", len(rows))
for r in rows:
    btn = (" BTNS=" + ",".join(r["buttons"])) if r["buttons"] else ""
    print(f'{r["cid"]} {r["who"]} {r["creation"][:16]} | {r["employer"][:16]} | {r["title"][:30]} | {r["text"][:140]}{btn}')
json.dump(rows, open("/home/ubuntu/hh_bot/out/actionable.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
