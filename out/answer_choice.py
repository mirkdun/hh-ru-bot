#!/usr/bin/env python3
"""Отправляет отклик с ответами на вопросы-выбор (radio/checkbox) + письмо.
Использование: python3 answer_choice.py <spec.json>
spec: {"vacancyId": "...", "letter": "...", "selections": [{"name": "task_...", "pick": "текст опции"}]}
"""
import json
import sys
import time

import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from bot.session import HhSession
from bot import respond as respond_mod

HASH = "be85e523ff0f84f85d0039ed1f6f5238573166"

SELECT_JS = r"""
(spec) => {
  const norm = s => (s||'').replace(/\s+/g,' ').trim().toLowerCase();
  const results = [];
  for (const sel of spec.selections) {
    const inputs = [...document.querySelectorAll(`input[name="${sel.name}"]`)];
    if (!inputs.length) { results.push({name: sel.name, ok: false, err: 'no inputs'}); continue; }
    const pick = norm(sel.pick);
    let target = null;
    for (const inp of inputs) {
      const lab = document.querySelector(`label[for="${inp.id}"]`) || inp.closest('label');
      const lt = norm(lab ? lab.innerText : inp.value);
      if (lt === pick || lt.startsWith(pick) || lt.includes(pick)) { target = inp; break; }
    }
    // fallback: exact by value
    if (!target) {
      for (const inp of inputs) { if (norm(inp.value) === pick) { target = inp; break; } }
    }
    if (!target) { results.push({name: sel.name, ok: false, err: 'option not found: ' + sel.pick}); continue; }
    target.click();
    target.dispatchEvent(new Event('change', {bubbles: true}));
    results.push({name: sel.name, ok: true, picked: target.value});
  }
  return results;
}
"""


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    vid = str(spec["vacancyId"])
    letter = spec.get("letter", "")
    s = HhSession()
    page = s.page
    page.goto(f"https://hh.ru/applicant/vacancy_response?vacancyId={vid}&resumeHash={HASH}", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    try:
        page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=2000)
    except Exception:
        pass
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(1500)

    st = respond_mod._state(page) or {}
    if not st.get("onResp"):
        print(json.dumps({"status": "no_form", "url": st.get("url"), "already": st.get("already")}, ensure_ascii=False))
        s.close()
        return

    sel_res = page.evaluate(SELECT_JS, {"selections": spec["selections"]})
    print("selections:", json.dumps(sel_res, ensure_ascii=False))
    bad = [r for r in sel_res if not r.get("ok")]
    if bad:
        print("ABORT: some selections failed")
        s.close()
        return

    # letter
    try:
        if st.get("toggle"):
            page.click('[data-qa="vacancy-response-letter-toggle"]', timeout=4000)
            page.wait_for_timeout(700)
        if letter:
            try:
                page.wait_for_selector('[data-qa="vacancy-response-popup-form-letter-input"]', timeout=5000)
            except Exception:
                pass
        ok = respond_mod._fill_native(page, '[data-qa="vacancy-response-popup-form-letter-input"]', letter)
        print("letter filled:", ok)
    except Exception as e:
        print("letter error:", e)

    # text answers
    text_answers = spec.get("text_answers") or {}
    filled_text = []
    for name, ans in text_answers.items():
        if not ans:
            continue
        done = respond_mod._fill_native(page, f'textarea[name="{name}"], input[name="{name}"]', ans)
        filled_text.append({"name": name, "filled": bool(done)})
    if filled_text:
        print("text filled:", json.dumps(filled_text, ensure_ascii=False))
        page.wait_for_timeout(500)

    page.wait_for_timeout(800)
    btn = page.query_selector('[data-qa="vacancy-response-submit-popup"]') or page.query_selector('button[type="submit"]')
    if not btn:
        print(json.dumps({"status": "error", "detail": "no submit"}, ensure_ascii=False))
        s.close()
        return
    try:
        disabled = btn.is_disabled()
    except Exception:
        disabled = False
    print("submit disabled:", disabled)
    if disabled:
        print(json.dumps({"status": "blocked_submit"}, ensure_ascii=False))
        s.close()
        return
    btn.click()
    page.wait_for_timeout(4000)

    after = respond_mod._state(page) or {}
    low = (after.get("snippet") or "").lower()
    if after.get("captcha") or after.get("captchaDialog"):
        print(json.dumps({"status": "captcha_required"}, ensure_ascii=False))
    elif after.get("already") or after.get("sent") or "вы откликнулись" in low or not after.get("onResp"):
        print(json.dumps({"status": "ok", "detail": "sent", "url": after.get("url")}, ensure_ascii=False))
    else:
        print(json.dumps({"status": "uncertain", "snippet": (after.get("snippet") or "")[:300]}, ensure_ascii=False))
    s.close()


if __name__ == "__main__":
    main()
