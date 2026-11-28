#!/usr/bin/env python3
"""Добавить сопроводительные письма к 3 свежим откликам без письма + ответить на 2 вопроса в чатах."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

OWN = "160893326"
LETTERS = {str(x["id"]): x.get("letter", "") for x in json.load(open("/home/ubuntu/hh_bot/out/approved_run3.json", encoding="utf-8"))}

ADD_LETTER = {  # chatId -> vacancyId
    "5812245264": "139527417",
    "5812243313": "139630829",
    "5812243977": "139201204",
}
ANSWERS = {
    "5812243313": "Здравствуйте! Спасибо за уточнение. Мои ожидания — от 200 000 ₽ gross, финальная сумма обсуждается с учётом задач и пакета.",
    "5812243977": "Да, гражданство Российской Федерации.",
}

s = HhSession()
page = s.page

def api_messages(cid):
    resp = s.context.request.get(
        f"https://chatik.hh.ru/chatik/api/chat_data?chatId={cid}&reason=connect&do_not_track_session_events=false",
        headers={"Accept": "application/json"})
    d = resp.json()
    return (((d.get("chat") or {}).get("messages") or {}).get("items")) or []

def open_chat(cid):
    page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(6000)
    try:
        b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
        if b: b.click(timeout=1500); page.wait_for_timeout(400)
    except Exception:
        pass

def add_letter(cid, vid):
    letter = LETTERS.get(vid, "")
    if not letter:
        return {"status": "no_letter_text"}
    open_chat(cid)
    btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
    if not btn:
        return {"status": "has_letter_or_no_button"}
    btn.click()
    page.wait_for_timeout(3000)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if not ta:
        return {"status": "no_textarea"}
    ta.click(timeout=8000)
    page.wait_for_timeout(300)
    ta.fill(letter)
    page.wait_for_timeout(500)
    ta.press("Enter")
    page.wait_for_timeout(4000)
    msgs = api_messages(cid)
    ok = any("RESPONSE_LETTER" in (m.get("resources") or {}) for m in msgs[:15])
    return {"status": "ok" if ok else "verify_fail"}

def answer_question(cid, text):
    msgs = api_messages(cid)
    if not msgs:
        return {"status": "no_messages"}
    last = msgs[-1]
    if str(last.get("participantId")) == OWN:
        return {"status": "already_answered", "tail": (last.get("text") or "")[:60]}
    open_chat(cid)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if not ta:
        return {"status": "no_textarea"}
    ta.click(timeout=8000)
    page.wait_for_timeout(300)
    ta.fill(text)
    page.wait_for_timeout(500)
    ta.press("Enter")
    page.wait_for_timeout(4000)
    msgs2 = api_messages(cid)
    sent = any(str(m.get("participantId")) == OWN and text[:25].lower() in (m.get("text") or "").lower() for m in msgs2[-3:])
    return {"status": "ok" if sent else "verify_fail"}

results = {}
for cid, vid in ADD_LETTER.items():
    try:
        res = add_letter(cid, vid)
    except Exception as e:
        res = {"status": "error", "detail": str(e)[:200]}
    results[f"letter_{vid}"] = {"chatId": cid, **res}
    print("LETTER", vid, cid, res, flush=True)
    time.sleep(3)

for cid, text in ANSWERS.items():
    try:
        res = answer_question(cid, text)
    except Exception as e:
        res = {"status": "error", "detail": str(e)[:200]}
    results[f"answer_{cid}"] = res
    print("ANSWER", cid, res, flush=True)
    time.sleep(3)

json.dump(results, open("/home/ubuntu/hh_bot/out/fix_letters_run3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ALL DONE", flush=True)
s.close()
