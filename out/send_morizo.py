#!/usr/bin/env python3
"""Ручная отправка отклика Morizo (138704092): текстовые ответы + чекбокс + письмо."""
import json
import sys
import time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

VID = "138704092"
HASH = "be85e523ff0f84f85d0039ed1f6f5238573166"

TEXT_ANSWERS = {
    "task_405458613_text": "Тула",
    "task_405458614_text": "Около 3 лет",
    "task_405458615_text": "от 200 000 ₽ gross (финальная сумма обсуждается с учётом задач и пакета)",
}
CHECK_LABEL = "Да, подтверждаю достоверность"

LETTER = ("Здравствуйте! Владимир Елагин, QA-инженер, 5 лет опыта, удалённо. Автотесты на Java: "
          "Selenide, Selenium, JUnit, REST Assured; API (REST, Postman, Swagger), SQL/PostgreSQL, Kafka, "
          "Jenkins, Jira. Есть опыт ручного тестирования и полного цикла: функциональное, регрессионное, "
          "интеграционное. В Сбербанке тестировал банковские сервисы (проект для крупного банка — мой профиль), "
          "в Ростелекоме — продуктовые команды. Финтех и e-commerce — сильные домены. Буду рад проекту Morizo. "
          "С уважением, Владимир Елагин, +7 993 535-82-20")

FILL_JS = r"""([sel, text]) => {
  const el = document.querySelector(sel);
  if (!el) return false;
  const proto = el.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
  setter.call(el, text);
  el.dispatchEvent(new Event('input', {bubbles: true}));
  el.dispatchEvent(new Event('change', {bubbles: true}));
  return true;
}"""

CHECK_JS = r"""(labelText) => {
  const norm = s => (s||'').replace(/\s+/g,' ').trim();
  const inputs = [...document.querySelectorAll('input[name^="task_"]')];
  for (const i of inputs) {
    if (i.type !== 'checkbox' && i.type !== 'radio') continue;
    const lab = document.querySelector('label[for="' + i.id + '"]') || i.closest('label');
    const t = norm(lab ? lab.innerText : '');
    if (t && t.includes(labelText)) {
      if (!i.checked) { i.click(); }
      return {ok: true, name: i.name, checked: i.checked};
    }
  }
  return {ok: false};
}"""

STATE_JS = r"""() => {
  const low = (document.body.innerText||'').replace(/\u00a0/g,' ').toLowerCase();
  const dlg = [...document.querySelectorAll('[role=dialog]')].map(d=>(d.innerText||'')).join(' ');
  return {
    url: location.href,
    already: low.includes('вы откликнулись'),
    sent: low.includes('отклик отправлен') || low.includes('ваш отклик'),
    captcha: /капч|captcha|не робот/i.test(dlg) || low.includes('я не робот'),
    onResp: location.href.includes('vacancy_response')
  };
}"""


def main():
    s = HhSession()
    page = s.page
    page.goto(f"https://hh.ru/applicant/vacancy_response?vacancyId={VID}&resumeHash={HASH}", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    try:
        page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=2000)
    except Exception:
        pass
    page.wait_for_timeout(1000)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(1500)

    st = page.evaluate(STATE_JS)
    print("state:", json.dumps({k: v for k, v in st.items() if k != "url"}, ensure_ascii=False), st["url"][:70])
    if st.get("already"):
        print("ALREADY responded"); s.close(); return
    if not st.get("onResp"):
        print("NO FORM, redirected"); s.close(); return

    # text answers
    for name, ans in TEXT_ANSWERS.items():
        sel = f'textarea[name="{name}"], input[name="{name}"]'
        ok = page.evaluate(FILL_JS, [sel, ans])
        print(f"text {name}: {'OK' if ok else 'FAIL'}")

    # checkbox
    r = page.evaluate(CHECK_JS, CHECK_LABEL)
    print("checkbox:", json.dumps(r, ensure_ascii=False))

    # letter
    try:
        page.click('[data-qa="vacancy-response-letter-toggle"]', timeout=4000)
        page.wait_for_timeout(800)
    except Exception as e:
        print("letter toggle err:", e)
    page.wait_for_selector('[data-qa="vacancy-response-popup-form-letter-input"]', timeout=6000)
    ok = page.evaluate(FILL_JS, ['[data-qa="vacancy-response-popup-form-letter-input"]', LETTER])
    print("letter:", "OK" if ok else "FAIL")

    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(800)

    # submit
    btn = page.query_selector('[data-qa="vacancy-response-submit-popup"]') or page.query_selector('button[type="submit"]')
    if not btn:
        print("NO SUBMIT BTN"); s.close(); return
    btn.click()
    page.wait_for_timeout(4000)
    st2 = page.evaluate(STATE_JS)
    print("after submit:", json.dumps({k: v for k, v in st2.items() if k != "url"}, ensure_ascii=False), st2["url"][:70])
    if st2.get("captcha"):
        print("CAPTCHA_REQUIRED")
    s.close()


if __name__ == "__main__":
    main()
