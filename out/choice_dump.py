#!/usr/bin/env python3
"""Дамп вопросов-выбор (radio/checkbox) формы отклика для vacancyId из argv[1]."""
import json
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from bot.session import HhSession

HASH = "be85e523ff0f84f85d0039ed1f6f5238573166"
VID = sys.argv[1]

DUMP_JS = r"""() => {
  window.scrollTo(0, document.body.scrollHeight);
  const norm = s => (s||'').replace(/\s+/g,' ').trim();
  const all = [...document.querySelectorAll('input[name^="task_"]')];
  const groups = {};
  all.forEach(i => { (groups[i.name] = groups[i.name] || []).push(i); });
  const out = [];
  for (const name in groups) {
    const els = groups[name];
    const first = els[0];
    const type = first.type || first.tagName;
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
    out.push({ name, type, count: els.length, q: q.slice(0, 300), opts });
  }
  return { url: location.href, totalNames: Object.keys(groups).length, groups: out };
}"""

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
