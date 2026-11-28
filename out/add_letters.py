from bot.session import HhSession
import json, time, sys
letters = json.load(open('out/letters_add.json'))
done = {"5807336832"}  # уже отправлено
s = HhSession()
page = s.page
def send_letter(cid, letter):
    page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(2800)
    try:
        page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=3000)
        time.sleep(0.6)
    except Exception:
        pass
    btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
    if not btn:
        return {"status":"no_button"}
    btn.click()
    time.sleep(3)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if not ta:
        return {"status":"no_textarea"}
    ta.click(timeout=8000)
    time.sleep(0.3)
    ta.fill(letter)
    time.sleep(0.5)
    ta.press("Enter")
    time.sleep(3)
    r = page.evaluate("""() => {
      const txt = (document.body.innerText||'').replace(/\\u00a0/g,' ');
      const btnGone = ![...document.querySelectorAll('button')].some(b=>/Добавить сопроводительное/i.test(b.innerText||''));
      const hasLetter = txt.includes('Елагин, +7 993 535-82-20');
      return {btnGone, hasLetter};
    }""")
    if r.get("btnGone") and r.get("hasLetter"):
        return {"status":"ok"}
    return {"status":"uncertain", "check": r}
results = {}
for cid, letter in letters.items():
    if cid in done:
        results[cid] = "already_done"
        continue
    try:
        res = send_letter(cid, letter)
    except Exception as e:
        res = {"status":"error", "detail": str(e)[:120]}
    results[cid] = res
    print(cid, "->", res, flush=True)
    time.sleep(2.5)
json.dump(results, open('out/letters_result.json','w'), ensure_ascii=False, indent=1)
print("ALL DONE", flush=True)
s.close()
