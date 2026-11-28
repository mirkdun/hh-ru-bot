#!/usr/bin/env python3
"""Поднять резюме hh.ru вручную (1 раз в день). Запускать после ~14:51 МСК."""
import sys, time, json
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession(); p = s.page
p.goto("https://hh.ru/applicant/profile/me", wait_until="domcontentloaded", timeout=30000)
p.wait_for_timeout(5000)
try:
    b = p.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=1200); p.wait_for_timeout(400)
except Exception: pass

info = p.evaluate(r"""() => {
  const out = [];
  const els = [...document.querySelectorAll('button, a, [role="button"]')];
  for (const e of els) {
    const t = (e.innerText || e.textContent || '').replace(/\u00a0/g,' ').trim();
    const qa = e.getAttribute('data-qa') || '';
    if (!t) continue;
    if (/поднять|поднятие|вверх|активиз/i.test(t) || /raise|update|podnyat/i.test(qa)) {
      out.push({tag: e.tagName, qa, text: t.slice(0,120), disabled: !!e.disabled});
    }
  }
  return out;
}""")
print("CANDIDATES:")
for c in info:
    print(" -", c["tag"], "|", c["qa"], "|", c["text"], "| disabled=", c["disabled"])

clicked = None
# 1) явная кнопка 'Поднять' (не 'автоматически')
for c in info:
    txt = c["text"].lower()
    if "автоматически" in txt:
        continue
    if c["tag"] == "BUTTON" and not c["disabled"] and ("поднять" in txt):
        clicked = c; break
# 2) ссылка/кнопка внутри карточки резюме с текстом 'Поднять'
if not clicked:
    for c in info:
        txt = c["text"].lower()
        if "автоматически" in txt: continue
        if "поднять" in txt and "можно сегодня" not in txt:
            clicked = c; break

result = {"found": bool(clicked), "clicked": clicked}
if clicked:
    try:
        # клик через Playwright по data-qa если есть, иначе по тексту
        if clicked["qa"]:
            el = p.query_selector(f'[data-qa="{clicked["qa"]}"]')
        else:
            el = p.get_by_text(clicked["text"], exact=False).first
        el.click(timeout=5000)
        p.wait_for_timeout(4000)
        result["after"] = p.evaluate("() => (document.body.innerText||'').replace(/\\u00a0/g,' ').slice(0,400)")
    except Exception as e:
        result["click_error"] = str(e)[:200]

json.dump(result, open("/home/ubuntu/hh_bot/out/raise_resume_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("RESULT:", json.dumps(result, ensure_ascii=False)[:600])
s.close()
