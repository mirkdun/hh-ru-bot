"""Скан чатов hh.ru: найти чаты, где последний реальный вопрос без ответа."""
import json, sys, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
from bot.chats import list_chats, get_thread

SERVICE = ["отклик на вакансию", "отказ", "присоединился", "сопроводительное",
           "сегодня", "вчера", "вакансия сохранена", "приглашение", "отклонил"]
QUESTION_HINTS = ["?", "узнать", "расскажите", "сколько", "есть ли", "какой", "какие",
                   "ожидания", "опыт", "формат", "готовы", "рассматриваете", "удобно"]

def is_service(t):
    low = t.lower()
    return any(k in low for k in SERVICE)

def looks_question(t):
    low = t.lower()
    return any(h in low for h in QUESTION_HINTS)

s = HhSession()
page = s.page
chats = list_chats(page)
print("TOTAL_CHATS", len(chats), flush=True)

results = {}
for c in chats:
    cid = c["id"]
    try:
        page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(2500)
        th = get_thread(page)
        tail = th.get("tail") or []
        # последний реальный (не служебный) месседж
        last = None
        for m in reversed(tail):
            if is_service(m["txt"]):
                continue
            last = m
            break
        if last is None:
            results[cid] = {"name": c["preview"], "status": "NO_REAL_MSG"}
            print(cid, "NO_REAL_MSG", flush=True)
            continue
        if last["own"]:
            results[cid] = {"name": c["preview"], "status": "OK"}
            print(cid, "OK", flush=True)
        elif looks_question(last["txt"]):
            results[cid] = {"name": c["preview"], "status": "NEEDS_ANSWER",
                            "q": last["txt"][:300], "tail": tail[-4:]}
            print(cid, "NEEDS_ANSWER", last["txt"][:120].replace("\n", " "), flush=True)
        else:
            results[cid] = {"name": c["preview"], "status": "LAST_NON_OWN_NO_Q", "last": last["txt"][:200]}
            print(cid, "LAST_NON_OWN_NO_Q", last["txt"][:100].replace("\n", " "), flush=True)
    except Exception as e:
        results[cid] = {"name": c["preview"], "status": "ERR", "err": str(e)[:120]}
        print(cid, "ERR", str(e)[:80], flush=True)
    time.sleep(0.4)

with open("/home/ubuntu/hh_bot/out/chat_scan.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print("DONE", len(results), flush=True)
s.close()
