"""Проверить chat_data ГНИВЦ на флаги состояния."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
s = HhSession()
for cid in ["5807603337", "5807336832"]:
    resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
    d = resp.json()
    chat = d.get("chat", {})
    print("==", cid)
    for k in ["id","state","isBlocked","blocked","canWrite","writeAllowed","status","type","participantsCount"]:
        if k in chat: print("  ", k, "=", chat[k])
    # все ключи chat кроме messages
    keys = [k for k in chat.keys() if k not in ("messages",)]
    print("   keys:", keys[:30])
s.close()
