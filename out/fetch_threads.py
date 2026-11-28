"""Получить полные треды чатов через chat_data API."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

IDS = sys.argv[1:]
s = HhSession()
page = s.page
page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(4000)

OWN_ID = "160893326"
for cid in IDS:
    url = f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false"
    resp = s.context.request.get(url, headers={"Accept": "application/json"})
    if resp.status != 200:
        print("ERR", cid, resp.status); continue
    body = resp.json()
    chat = body.get("chat", {})
    msgs = (chat.get("messages") or {}).get("items", [])
    has_more = (chat.get("messages") or {}).get("hasMore")
    print("="*90)
    print("CHAT", cid, "n=", len(msgs), "hasMore=", has_more)
    for m in msgs:
        pd = m.get("participantDisplay") or {}
        own = str(m.get("participantId")) == OWN_ID
        who = "OWN" if own else ("BOT" if pd.get("isBot") else "EMP:" + (pd.get("name") or "?"))
        txt = (m.get("text") or "").replace("\n", " | ")
        btns = [b.get("text") for b in ((m.get("actions") or {}).get("text_buttons") or [])]
        btn = (" BTNS=" + ",".join(btns)) if btns else ""
        print(f'[{m.get("creationTime","")[:16]}] {who}: {txt[:220]}{btn}')
    time.sleep(0.3)
s.close()
