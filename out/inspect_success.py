"""Проверить типы сообщений в успешном чате 5807598563."""
import sys, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
s = HhSession()
resp = s.context.request.get("https://chatik.hh.ru/chatik/api/chat_data?chatId=5807598563&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
d = resp.json()
items = (d.get("chat",{}).get("messages") or {}).get("items",[])
for m in items:
    print(json.dumps({k:m.get(k) for k in ["type","participantId","creationTime","text"]}, ensure_ascii=False)[:250])
s.close()
