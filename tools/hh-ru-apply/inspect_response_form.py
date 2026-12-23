"""Read-only inspection of a vacancy response form state."""
import json
import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from bot.session import HhSession
from bot import respond as respond_mod

FORM_JS = r"""() => {
  const norm = s => (s || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
  const warnings = [...document.querySelectorAll('[data-qa="hidden-resume-warning"], [role="alert"], .magritte-alert, [class*="alert"], [class*="warning"]')]
    .map(el => ({
      qa: el.getAttribute('data-qa') || '',
      cls: el.className || '',
      visible: !!(el.offsetWidth || el.offsetHeight),
      text: norm(el.innerText).slice(0, 700)
    }))
    .filter(x => x.text);
  return {
    url: location.href,
    bodyStart: norm(document.body.innerText).slice(0, 1800),
    warnings
  };
}"""


SNAP_JS = r"""() => {
  const norm = s => (s || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
  return {
    url: location.href,
    bodyStart: norm(document.body.innerText).slice(0, 1800),
    buttons: [...document.querySelectorAll('button, a')].map(el => ({
      tag: el.tagName,
      text: norm(el.innerText).slice(0, 180),
      qa: el.getAttribute('data-qa') || '',
      href: el.href || '',
      visible: !!(el.offsetWidth || el.offsetHeight),
      disabled: !!el.disabled
    })).filter(x => x.text && x.visible).slice(0, 100)
  };
}"""


def inspect_click_flow(vid):
    s = HhSession()
    try:
        s.page.goto(f"https://hh.ru/vacancy/{vid}", wait_until="domcontentloaded", timeout=30000)
        s.page.wait_for_timeout(3500)
        before = s.page.evaluate(SNAP_JS)
        link = s.page.query_selector('[data-qa="vacancy-response-link-top"]')
        clicked = False
        if link:
            link.click(timeout=5000)
            clicked = True
        s.page.wait_for_timeout(2500)
        after_click = s.page.evaluate(SNAP_JS)
        confirm_clicked = False
        for el in s.page.query_selector_all('button'):
            try:
                qa = el.get_attribute('data-qa') or ''
                txt = (el.inner_text() or '').strip()
                visible = el.is_visible()
                if visible and (qa == 'relocation-warning-confirm' or 'всё равно' in txt.lower() or 'все равно' in txt.lower() or 'откликнуться' in txt.lower()):
                    el.click(timeout=3000)
                    confirm_clicked = {"qa": qa, "text": txt}
                    break
            except Exception:
                pass
        s.page.wait_for_timeout(4000)
        after_confirm = s.page.evaluate(SNAP_JS)
        state = respond_mod._state(s.page)
        print(json.dumps({
            "clicked": clicked,
            "confirm_clicked": confirm_clicked,
            "before": before,
            "after_click": after_click,
            "after_confirm": after_confirm,
            "state": state,
        }, ensure_ascii=False, indent=1))
        return 0
    finally:
        s.close()


def inspect_click_flow2(vid):
    events = []
    s = HhSession()
    try:
        page = s.page

        def on_request(req):
            u = req.url
            if req.method != "GET" or "vacancy_response" in u or "relocation" in u or "negotiation" in u:
                events.append({"kind": "request", "method": req.method, "url": u[:500]})

        def on_response(resp):
            u = resp.url
            if resp.request.method != "GET" or "vacancy_response" in u or "relocation" in u or "negotiation" in u:
                events.append({"kind": "response", "status": resp.status, "method": resp.request.method, "url": u[:500]})

        page.on("request", on_request)
        page.on("response", on_response)

        def snap(label):
            data = page.evaluate(SNAP_JS)
            data["label"] = label
            data["links"] = page.evaluate(r"""() => [...document.querySelectorAll('[data-qa="vacancy-response-link-top"]')].map(el => ({
                text: (el.innerText || '').trim(),
                href: el.href || '',
                target: el.getAttribute('target') || '',
                rel: el.getAttribute('rel') || '',
                visible: !!(el.offsetWidth || el.offsetHeight),
                outer: (el.outerHTML || '').slice(0, 500)
            }))""")
            data["storage"] = page.evaluate(r"""() => ({
                localKeys: Object.keys(localStorage).slice(0, 200),
                sessionKeys: Object.keys(sessionStorage).slice(0, 200),
                relocationLocal: Object.keys(localStorage).filter(k => k.toLowerCase().includes('reloc')).map(k => [k, localStorage.getItem(k)]),
                relocationSession: Object.keys(sessionStorage).filter(k => k.toLowerCase().includes('reloc')).map(k => [k, sessionStorage.getItem(k)])
            })""")
            data["pages"] = [p.url for p in s.context.pages]
            return data

        def first_visible(selector):
            for el in page.query_selector_all(selector):
                try:
                    if el.is_visible():
                        return el
                except Exception:
                    pass
            return None

        snaps = []
        page.goto(f"https://hh.ru/vacancy/{vid}", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        snaps.append(snap("loaded"))

        click_results = []
        link = first_visible('[data-qa="vacancy-response-link-top"]')
        if link:
            try:
                link.click(timeout=5000)
                click_results.append({"step": "first", "ok": True})
            except Exception as e:
                click_results.append({"step": "first", "ok": False, "error": str(e)[:300]})
        page.wait_for_timeout(3000)
        snaps.append(snap("after_first_click"))

        confirm = first_visible('button[data-qa="relocation-warning-confirm"]')
        if confirm:
            try:
                confirm.click(timeout=5000)
                click_results.append({"step": "confirm", "ok": True})
            except Exception as e:
                click_results.append({"step": "confirm", "ok": False, "error": str(e)[:300]})
        else:
            click_results.append({"step": "confirm", "ok": False, "error": "not visible"})
        page.wait_for_timeout(3000)
        snaps.append(snap("after_confirm"))

        link = first_visible('[data-qa="vacancy-response-link-top"]')
        if link:
            try:
                link.click(timeout=5000)
                click_results.append({"step": "second", "ok": True})
            except Exception as e:
                click_results.append({"step": "second", "ok": False, "error": str(e)[:300]})
        else:
            click_results.append({"step": "second", "ok": False, "error": "link not visible"})
        page.wait_for_timeout(6000)
        snaps.append(snap("after_second_click"))

        print(json.dumps({"click_results": click_results, "snaps": snaps, "events": events, "state": respond_mod._state(page)}, ensure_ascii=False, indent=1))
        return 0
    finally:
        s.close()


def main():
    if len(sys.argv) < 3:
        print(json.dumps({"error": "usage: inspect_response_form.py <vacancyId> <resumeHash> [employerId]"}, ensure_ascii=False))
        return 1
    if sys.argv[1] == "--click-flow":
        return inspect_click_flow(sys.argv[2])
    if sys.argv[1] == "--click-flow2":
        return inspect_click_flow2(sys.argv[2])
    vid, resume_hash = sys.argv[1], sys.argv[2]
    employer = sys.argv[3] if len(sys.argv) > 3 else None
    url = f"https://hh.ru/applicant/vacancy_response?vacancyId={vid}&resumeHash={resume_hash}"
    if employer:
        url += f"&employerId={employer}"
    url += "&hhtmFrom=vacancy"
    s = HhSession()
    try:
        s.page.goto(url, wait_until="domcontentloaded", timeout=30000)
        s.page.wait_for_timeout(5000)
        state = respond_mod._state(s.page)
        form = s.page.evaluate(FORM_JS)
        print(json.dumps({"state": state, "form": form}, ensure_ascii=False, indent=1))
        return 0
    finally:
        s.close()


if __name__ == "__main__":
    sys.exit(main())
