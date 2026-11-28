#!/usr/bin/env python3
"""Читает вопросы-выбор (radio/checkbox) в форме отклика Morizo."""
import json
import sys
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

VID = "138704092"
HASH = "be85e523ff0f84f85d0039ed1f6f5238573166"

INSPECT_JS = r"""() => {
  const inputs = [...document.querySelectorAll('input[type=radio],input[type=checkbox]')]
    .filter(i => i.name && i.name.startsWith('task_'));
  const groups = {};
  inputs.forEach(i => { (groups[i.name] = groups[i.name] || []).push(i); });
  const out = [];
  for (const name in groups) {
    const first = groups[name][0];
    let q = '';
    let el = first;
    for (let k = 0; k < 8 && el; k++) {
      el = el.parentElement;
      if (el && el.innerText && el.innerText.trim().length > 10 && el.innerText.trim().length < 400) {
        q = el.innerText.trim();
        if (q.includes('?')) break;
      }
    }
    const opts = groups[name].map(i => {
      const lab = document.querySelector('label[for="' + i.id + '"]') || i.closest('label');
      return (lab ? lab.innerText : i.value).trim().replace(/\s+/g, ' ');
    });
    out.push({ name, q: q.replace(/\s+/g, ' ').slice(0, 250), opts });
  }
  return { url: location.href, groups: out };
}"""


def main():
    s = HhSession()
    page = s.page
    page.goto(f"https://hh.ru/applicant/vacancy_response?vacancyId={VID}&resumeHash={HASH}", wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    try:
        page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=2000)
    except Exception:
        pass
    page.wait_for_timeout(1000)
    r = page.evaluate(INSPECT_JS)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    s.close()


if __name__ == "__main__":
    main()
