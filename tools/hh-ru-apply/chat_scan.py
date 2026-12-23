#!/usr/bin/env python3
"""Read-only hh.ru chat scan through the logged-in browser page."""
import json
import os
import re
import sys
import time
from datetime import datetime, timezone, timedelta

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from bot.session import HhSession

OUT_DIR = os.path.join(REPO_ROOT, "out")
CHATS_API = "https://chatik.hh.ru/chatik/api/chats?filterUnread=false&filterHasTextMessage=false&do_not_track_session_events=false"
CHAT_DATA_API = "https://chatik.hh.ru/chatik/api/chat_data?chatId={chat_id}&reason=connect&do_not_track_session_events=false"

FETCH_JS = """async (url) => {
  const r = await fetch(url, {credentials: 'include', headers: {'Accept': 'application/json'}});
  const text = await r.text();
  let data = null;
  try { data = JSON.parse(text); } catch (e) {}
  return {status: r.status, data, text: text.slice(0, 500)};
}"""

REJECT_PATTERNS = [
    "не готовы пригласить", "не можем пригласить", "не сможем пригласить",
    "не готовы двигаться", "закрыли эту позицию", "позиция закрыта",
    "уже закрыли", "не рассматриваем", "к сожалению, сейчас мы не",
    "not ready to invite", "unfortunately, we are not",
]
INFO_PATTERNS = [
    "рассмотрим ваше резюме", "рассмотрим резюме", "взяли ваше резюме в работу",
    "спасибо за отклик", "спасибо за интерес", "интересное резюме",
    "ваши ответы отправлены", "передам резюме", "рассмотрит ваше резюме",
    "в случае положительного", "напишет в этом же чате", "мы свяжемся с вами",
    "передала резюме", "отправили резюме", "благодарим за ваш отклик",
    "если ваш отклик его заинтересует", "остаемся на связи",
    "изучим информацию", "вернемся с предложением", "спасибо за ответы",
    "продолжаем рассматривать", "кандидатура остается", "кандидатура остаётся",
    "если мы примем положительное решение", "обязательно свяжемся",
]
QUESTION_PATTERNS = [
    "?", "хотел бы узнать", "расскажите", "планируете", "сколько", "есть ли",
    "какой ", "какие ", "ожидания", "подтвердить", "работали ли", "использовали ли",
    "применяете", "владеете", "сможете", "готовы", "рассматриваете", "удобно ли",
    "когда сможете", "на каком этапе", "формат работы", "опыт работы",
]


def norm(text):
    return (text or "").replace("\u00a0", " ").replace("\n", " ").strip()


def parse_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def age_days(value, now):
    dt = parse_dt(value)
    if not dt:
        return None
    return (now - dt.astimezone(timezone.utc)).total_seconds() / 86400


def classify(text):
    low = norm(text).lower()
    if any(x in low for x in REJECT_PATTERNS):
        return "REJECT"
    if any(x in low for x in INFO_PATTERNS):
        return "INFO"
    if any(x in low for x in QUESTION_PATTERNS):
        return "QUESTION"
    return "OTHER"


def fetch_json(page, url):
    result = page.evaluate(FETCH_JS, url)
    if result.get("status") != 200 or result.get("data") is None:
        return {"error": f"http {result.get('status')}", "detail": result.get("text", "")[:200]}
    return result["data"]


def fetch_all_chats(page):
    chats = {}
    display = {}
    cursor = None
    for _ in range(30):
        url = CHATS_API + (f"&from={cursor}" if cursor else "")
        body = fetch_json(page, url)
        if "error" in body:
            return {"error": body["error"], "detail": body.get("detail", "")}
        container = body.get("chats") or {}
        items = container.get("items") or []
        for chat in items:
            chats[str(chat.get("id"))] = chat
        display.update(body.get("chatsDisplayInfo") or {})
        cursor = container.get("nextFrom")
        if not cursor or not items:
            break
        time.sleep(0.2)
    return {"chats": chats, "display": display}


def summarize_message(msg, own_id):
    participant = msg.get("participantDisplay") or {}
    actions = msg.get("actions") or {}
    return {
        "id": msg.get("id"),
        "creationTime": msg.get("creationTime"),
        "participantId": str(msg.get("participantId") or ""),
        "own": str(msg.get("participantId") or "") == own_id,
        "isBot": bool(participant.get("isBot")),
        "name": participant.get("name") or "",
        "text": norm(msg.get("text"))[:500],
        "buttons": [b.get("text") for b in (actions.get("text_buttons") or [])],
        "resources": msg.get("resources") or {},
        "applicantState": ((msg.get("workflowTransition") or {}).get("applicantState")),
    }


def chat_row(chat, info, own_id, now):
    last = chat.get("lastMessage") or {}
    participant = last.get("participantDisplay") or {}
    actions = last.get("actions") or {}
    text = norm(last.get("text"))
    cls = classify(text)
    buttons = [b.get("text") for b in (actions.get("text_buttons") or [])]
    if buttons and cls == "OTHER":
        cls = "QUESTION"
    resources = chat.get("resources") or {}
    return {
        "chatId": str(chat.get("id")),
        "type": chat.get("type"),
        "vacancyId": (resources.get("VACANCY") or [None])[0],
        "topicId": (resources.get("NEGOTIATION_TOPIC") or [None])[0],
        "title": info.get("title") or "",
        "employer": info.get("subtitle") or "",
        "unreadCount": chat.get("unreadCount") or 0,
        "lastActivityTime": chat.get("lastActivityTime"),
        "lastMessageCreationTime": last.get("creationTime"),
        "lastMessageAgeDays": age_days(last.get("creationTime"), now),
        "lastFromOwn": str(last.get("participantId") or "") == own_id,
        "lastFromBot": bool(participant.get("isBot")),
        "lastFromName": participant.get("name") or "",
        "lastMessageText": text[:350],
        "buttons": buttons,
        "classification": cls,
    }


def response_letter_state(messages, own_id):
    response_seen = False
    response_time = None
    has_letter = False
    for msg in messages[:20]:
        resources = msg.get("resources") or {}
        unknown = resources.get("UNKNOWN") or []
        state = msg.get("applicantState")
        if str(msg.get("participantId") or "") == own_id and ("response" in unknown or state == "RESPONSE"):
            response_seen = True
            response_time = response_time or msg.get("creationTime")
            if "RESPONSE_LETTER" in resources:
                has_letter = True
        if "RESPONSE_LETTER" in resources:
            has_letter = True
    return response_seen, response_time, has_letter


def main():
    started = datetime.now(timezone.utc)
    session = HhSession()
    page = session.page
    try:
        page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2500)
        fetched = fetch_all_chats(page)
        if "error" in fetched:
            print(json.dumps({"error": fetched["error"], "detail": fetched.get("detail", "")}, ensure_ascii=False))
            return 0
        chats = fetched["chats"]
        display = fetched["display"]
        own_id = "160893326"
        for chat in chats.values():
            if chat.get("currentParticipantId"):
                own_id = str(chat.get("currentParticipantId"))
                break
        rows = [chat_row(chat, display.get(cid) or {}, own_id, started) for cid, chat in chats.items()]
        rows.sort(key=lambda row: row.get("lastActivityTime") or "", reverse=True)

        actionable = []
        unread = []
        for row in rows:
            fresh = row["lastMessageAgeDays"] is None or row["lastMessageAgeDays"] <= 7
            if row["unreadCount"] > 0:
                unread.append(row)
            if row["type"] == "NEGOTIATION" and not row["lastFromOwn"] and row["classification"] in ("QUESTION", "OTHER") and (fresh or row["unreadCount"] > 0):
                actionable.append(row)

        thread_ids = {row["chatId"] for row in actionable}
        recent_negotiations = [
            row for row in rows
            if row["type"] == "NEGOTIATION" and row["lastMessageAgeDays"] is not None and row["lastMessageAgeDays"] <= 4
        ]
        thread_ids.update(row["chatId"] for row in recent_negotiations)

        threads = {}
        missing_letters = []
        letters_checked = 0
        for chat_id in sorted(thread_ids, key=int):
            data = fetch_json(page, CHAT_DATA_API.format(chat_id=chat_id))
            if "error" in data:
                threads[chat_id] = {"error": data["error"]}
                continue
            chat = data.get("chat") or {}
            raw_messages = ((chat.get("messages") or {}).get("items")) or []
            messages = [summarize_message(msg, own_id) for msg in raw_messages]
            write = chat.get("writePossibility") or {}
            threads[chat_id] = {
                "writePossibility": write,
                "messageCount": len(messages),
                "hasMore": bool((chat.get("messages") or {}).get("hasMore")),
                "messages": messages[-20:],
            }
            row = next((r for r in rows if r["chatId"] == chat_id), None)
            if row and row["type"] == "NEGOTIATION":
                response_seen, response_time, has_letter = response_letter_state(messages, own_id)
                response_age = age_days(response_time, started)
                if response_seen and response_age is not None and response_age <= 2.2:
                    letters_checked += 1
                    if not has_letter:
                        missing = dict(row)
                        missing["responseTime"] = response_time
                        missing["writePossibility"] = write
                        missing_letters.append(missing)
            time.sleep(0.12)

        result = {
            "scannedAt": started.isoformat(),
            "totalChats": len(chats),
            "ownParticipantId": own_id,
            "counts": {
                "unreadChats": len(unread),
                "unreadMessages": sum(row["unreadCount"] for row in unread),
                "actionable": len(actionable),
                "questions": sum(1 for row in actionable if row["classification"] == "QUESTION"),
                "other": sum(1 for row in actionable if row["classification"] == "OTHER"),
                "recentLettersChecked": letters_checked,
                "recentMissingLetters": len(missing_letters),
            },
            "actionable": actionable,
            "unread": unread,
            "missingLettersRecent": missing_letters,
            "topRows": rows[:80],
            "allRows": rows,
            "threads": threads,
        }
        os.makedirs(OUT_DIR, exist_ok=True)
        path = os.path.join(OUT_DIR, "chat_scan_live.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        result["file"] = path
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
