"""Read-only inspection of public vacancy pages and their response controls."""
import json
import os
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from bot.session import HhSession

INSPECT_JS = r"""() => {
  const norm = s => (s || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
  const body = norm(document.body.innerText);
  const controls = [...document.querySelectorAll('a,button')].map(el => ({
    tag: el.tagName,
    text: norm(el.innerText).slice(0, 160),
    href: el.href || '',
    qa: el.getAttribute('data-qa') || '',
    disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true',
    visible: !!(el.offsetWidth || el.offsetHeight)
  })).filter(x => /отклик|response/i.test(x.text + ' ' + x.href + ' ' + x.qa));
  const markers = ['Вы откликнулись', 'Откликнуться', 'в архиве', 'Вакансия в архиве', 'прямой работодатель', 'видимость резюме'];
  const snippets = {};
  for (const m of markers) {
    const i = body.toLowerCase().indexOf(m.toLowerCase());
    if (i >= 0) snippets[m] = body.slice(Math.max(0, i - 160), i + 300);
  }
  return {
    url: location.href,
    title: document.title,
    bodyStart: body.slice(0, 1200),
    already: body.toLowerCase().includes('вы откликнулись'),
    archived: body.toLowerCase().includes('вакансия в архиве') || body.toLowerCase().includes('в архиве'),
    controls,
    snippets
  };
}"""


def main():
    ids = sys.argv[1:]
    if not ids:
        print(json.dumps({"error": "usage: inspect_vacancies.py <vacancyId...>"}, ensure_ascii=False))
        return 1
    s = HhSession()
    page = s.page
    out = {}
    try:
        for vid in ids:
            try:
                page.goto(f"https://hh.ru/vacancy/{vid}", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4500)
                try:
                    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
                    if b:
                        b.click(timeout=1200)
                        page.wait_for_timeout(400)
                except Exception:
                    pass
                out[str(vid)] = page.evaluate(INSPECT_JS)
            except Exception as e:
                out[str(vid)] = {"error": f"{type(e).__name__}: {e}"}
            time.sleep(2)
    finally:
        s.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
