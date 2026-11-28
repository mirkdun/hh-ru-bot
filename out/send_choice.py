#!/usr/bin/env python3
"""Отправка отклика с вопросами-выбор через реальные клики Playwright + письмо + текстовые ответы.
spec.json: {"vacancyId","letter","selections":[{"name","pick"}],"text_answers":{name:ans}}
"""
import json
import sys
import time

sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
from bot import respond as respond_mod

HASH = "be85e523ff0f84f85d0039ed1f6f5238573166"

OPTIONS_JS = r"""
(names) => {
  const norm = s => (s||'').replace(/\s+/g,' ').trim().toLowerCase();
  const out = {};
  for (const name of names) {
    const inputs = [...document.querySelectorAll(`input[name="${name}"]`)];
    out[name] = inputs.map(inp => {
      const lab = inp.closest('label');
      return { value: inp.value, label: norm(lab ? lab.innerText : inp.value), checked: inp.checked };
    });
  }
  return out;
}
"""


def norm(s):
    return " ".join((s or "").split()).lower()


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
        print(json.dumps({"status": "no_form", "already": st.get("already"), "url": st.get("url")}, ensure_ascii=False))
        s.close(); return

    names = [sel["name"] for sel in spec.get("selections", [])]
    opts = page.evaluate(OPTIONS_JS, names) if names else {}
    clicked = []
    for sel in spec.get("selections", []):
        pick = norm(sel["pick"])
        cands = opts.get(sel["name"]) or []
        target = None
        for c in cands:
            if c["label"] == pick or c["label"].startswith(pick) or pick in c["label"]:
                target = c; break
        if not target:
            print("NO OPTION", sel["name"], pick, "avail:", [c["label"] for c in cands])
            s.close(); return
        # real click on the input
        locator = page.locator(f'input[name="{sel["name"]}"][value="{target["value"]}"]')
        try:
            locator.click(timeout=4000)
        except Exception as e:
            # fallback: click via JS then dispatch input
            page.evaluate(f"""() => {{
              const inp = document.querySelector('input[name="{sel["name"]}"][value="{target["value"]}"]');
              if (inp) {{ inp.click(); inp.dispatchEvent(new Event('input', {{bubbles:true}})); }}
            }}""")
        page.wait_for_timeout(300)
        clicked.append({"name": sel["name"], "value": target["value"], "label": target["label"]})
    print("clicked:", json.dumps(clicked, ensure_ascii=False))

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
        print("letter:", ok)
    except Exception as e:
        print("letter err", e)

    # text answers
    for name, ans in (spec.get("text_answers") or {}).items():
        if ans:
            done = respond_mod._fill_native(page, f'textarea[name="{name}"], input[name="{name}"]', ans)
            print("text", name, done)

    page.wait_for_timeout(800)
    btn = page.query_selector('[data-qa="vacancy-response-submit-popup"]') or page.query_selector('button[type="submit"]')
    if not btn:
        print(json.dumps({"status": "error", "detail": "no submit"})); s.close(); return
    if btn.is_disabled():
        print(json.dumps({"status": "blocked_submit"})); s.close(); return
    btn.click()
    # poll up to 40s
    deadline = time.time() + 40
    final = None
    while time.time() < deadline:
        page.wait_for_timeout(2000)
        st2 = respond_mod._state(page) or {}
        if st2.get("already") or st2.get("sent"):
            final = {"status": "ok", "detail": "sent"}; break
        if st2.get("captcha") or st2.get("captchaDialog"):
            final = {"status": "captcha_required"}; break
        if not st2.get("onResp"):
            final = {"status": "redirected", "url": st2.get("url")}; break
    if final is None:
        final = {"status": "uncertain", "snippet": (st2.get("snippet") or "")[:300]}
    print(json.dumps(final, ensure_ascii=False))
    s.close()


if __name__ == "__main__":
    main()
