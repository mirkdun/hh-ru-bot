"""Retro-add cover letters to existing hh.ru application chats."""
import json
import os
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)

from bot.session import HhSession


def fill_textarea(page, selector, text):
    return page.evaluate(
        """([sel, text]) => {
            const el = document.querySelector(sel);
            if (!el) return false;
            const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
            setter.call(el, text);
            el.dispatchEvent(new Event('input', {bubbles: true}));
            el.dispatchEvent(new Event('change', {bubbles: true}));
            return true;
        }""",
        [selector, text],
    )


def send_letter(page, chat_id, letter):
    page.goto(f"https://hh.ru/chat/{chat_id}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(6000)
    for sel in (
        'button[data-qa="cookies-policy-informer-accept"]',
        'button[data-qa="relocation-warning-confirm"]',
    ):
        try:
            b = page.query_selector(sel)
            if b:
                b.click(timeout=1500)
                page.wait_for_timeout(500)
        except Exception:
            pass
    btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
    if not btn:
        return {"status": "no_button"}
    btn.click()
    page.wait_for_timeout(2500)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if not ta:
        return {"status": "no_textarea"}
    if not fill_textarea(page, 'textarea[data-qa="text-input"]', letter):
        return {"status": "fill_failed"}
    page.wait_for_timeout(500)
    ta.press("Enter")
    page.wait_for_timeout(4000)
    check = page.evaluate(
        """() => {
            const txt = (document.body.innerText || '').replace(/\\u00a0/g, ' ');
            return {
                btnGone: ![...document.querySelectorAll('button')].some(b => /Добавить сопроводительное/i.test(b.innerText || '')),
                hasLetter: txt.includes('Елагин, +7 993 535-82-20')
            };
        }"""
    )
    if check.get("btnGone") and check.get("hasLetter"):
        return {"status": "ok"}
    return {"status": "uncertain", "check": check}


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"error": "usage: fix_letters.py <spec.json>"}, ensure_ascii=False))
        return 1
    spec_path = sys.argv[1]
    items = json.load(open(spec_path, encoding="utf-8"))
    if not isinstance(items, list):
        print(json.dumps({"error": "spec must be an array"}, ensure_ascii=False))
        return 1
    s = HhSession()
    page = s.page
    results = []
    try:
        for item in items:
            chat_id = str(item.get("chatId") or "")
            vacancy_id = str(item.get("vacancyId") or item.get("id") or "")
            letter = item.get("letter") or ""
            row = {"chatId": chat_id, "vacancyId": vacancy_id}
            if not chat_id or not vacancy_id or not letter:
                results.append({**row, "status": "bad_spec"})
                continue
            try:
                res = send_letter(page, chat_id, letter)
            except Exception as e:
                res = {"status": "error", "detail": str(e)[:200]}
            results.append({**row, **res})
            print(json.dumps(results[-1], ensure_ascii=False), flush=True)
            time.sleep(3)
    finally:
        s.close()
    out = {"results": results, "sent": sum(1 for r in results if r.get("status") == "ok")}
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
