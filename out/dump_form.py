#!/usr/bin/env python3
"""Полный дамп полей формы отклика Morizo: radio/checkbox/text + текст вопросов."""
import json
import sys
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

VID = "138704092"
HASH = "be85e523ff0f84f85d0039ed1f6f5238573166"

DUMP_JS = r"""() => {
  // scroll to bottom to render all questions
  window.scrollTo(0, document.body.scrollHeight);
  const norm = s => (s||'').replace(/\s+/g,' ').trim();
  // find common ancestor of all task_ inputs
  const all = [...document.querySelectorAll('[name^="task_"]')];
  const types = {};
  all.forEach(i => { types[i.type || i.tagName] = (types[i.type||i.tagName]||0)+1; });
  const groups = {};
  all.forEach(i => { (groups[i.name] = groups[i.name] || []).push(i); });
  const out = [];
  for (const name in groups) {
    const els = groups[name];
    const first = els[0];
    const type = first.type || first.tagName;
    // question text: climb up to find text ending with ?
    let q = '';
    let el = first;
    for (let k = 0; k < 10 && el; k++) {
      el = el.parentElement;
      if (!el) break;
      const t = norm(el.innerText);
      if (t.length > 15 && t.length < 500) { q = t; if (t.includes('?')) break; }
    }
    let opts = null;
    if (type === 'radio' || type === 'checkbox') {
      opts = els.map(i => {
        const lab = document.querySelector('label[for="' + i.id + '"]') || i.closest('label');
        return norm(lab ? lab.innerText : i.value);
      });
    }
    out.push({ name, type, count: els.length, q: q.slice(0, 260), opts });
  }
  return { url: location.href, types, totalNames: Object.keys(groups).length, groups: out };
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
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(1500)
    r = page.evaluate(DUMP_JS)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    s.close()


if __name__ == "__main__":
    main()
