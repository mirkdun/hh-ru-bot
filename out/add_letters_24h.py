"""Добавить сопроводительные письма в 8 откликов за 24ч."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

MAP = {  # chatId -> (vacancyId, letter)
 "5807598563": ("135721205", None),
 "5807598828": ("138972461", None),
 "5807599145": ("138962594", None),
 "5807600045": ("139673001", None),
 "5807602728": ("139531174", None),
 "5807603337": ("139544165", None),
 "5807608095": ("131665795", None),
 "5807610740": ("138721365", None),
}
letters = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json"))
items = [(cid, vid, letters[vid]) for cid, (vid, _) in MAP.items()]

s = HhSession(); page = s.page

def send_letter(cid, letter):
    page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(6000)
    try:
        b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
        if b: b.click(timeout=1500); page.wait_for_timeout(400)
    except Exception: pass
    btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
    if not btn:
        return {"status": "no_button"}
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
    r = page.evaluate("""() => {
      const txt = (document.body.innerText||'').replace(/\\u00a0/g,' ');
      const btnGone = ![...document.querySelectorAll('button')].some(b=>/Добавить сопроводительное/i.test(b.innerText||''));
      const hasLetter = txt.includes('Елагин, +7 993 535-82-20');
      return {btnGone, hasLetter};
    }""")
    if r.get("btnGone") and r.get("hasLetter"):
        return {"status": "ok"}
    return {"status": "uncertain", "check": r}

results = {}
for cid, vid, letter in items:
    try:
        res = send_letter(cid, letter)
    except Exception as e:
        res = {"status": "error", "detail": str(e)[:150]}
    results[cid] = {"vacancyId": vid, **res}
    print(cid, vid, "->", res, flush=True)
    time.sleep(3)
json.dump(results, open("/home/ubuntu/hh_bot/out/letters_24h_result.json", "w"), ensure_ascii=False, indent=1)
print("ALL DONE", flush=True)
s.close()
