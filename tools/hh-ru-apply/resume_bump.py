#!/usr/bin/env python3
"""Бесплатное «поднять в поиске» для резюме пользователя.

НЕ платное продвижение: кликает только штатную кнопку resume-update-button
на странице профиля hh.ru и подтверждает обновление по тексту «Обновлено».
Вывод: одна строка JSON в конце stdout.
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from bot.session import HhSession  # noqa: E402


def norm(s):
    return (s or "").replace("\u00a0", " ").strip()


def main():
    out = {"op": "resume_bump", "clicked": False}
    s = HhSession()
    try:
        page = s.page
        page.goto("https://hh.ru/applicant/resumes", wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        try:
            page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=2000)
        except Exception:
            pass

        before = page.evaluate(
            """() => {
              const norm = s => (s||'').replace(/\\s+/g,' ').trim();
              const link = document.querySelector('a[data-qa^="resume-card-link-"]');
              const btn = document.querySelector('button[data-qa^="resume-update-button"]');
              return {
                resumeText: link ? norm(link.innerText).slice(0, 120) : null,
                btnPresent: !!btn,
                btnVisible: btn ? !!(btn.offsetWidth || btn.offsetHeight) : false,
                btnDisabled: btn ? !!btn.disabled : null
              };
            }"""
        )
        out["before"] = before
        if not (before.get("btnPresent") and before.get("btnVisible")):
            out["error"] = "update button not found or not visible"
            print(json.dumps(out, ensure_ascii=False))
            return

        if before.get("btnDisabled"):
            out["error"] = "update button disabled (cooldown?)"
            print(json.dumps(out, ensure_ascii=False))
            return

        page.click('button[data-qa^="resume-update-button"]', timeout=5000)
        out["clicked"] = True
        page.wait_for_timeout(4000)

        after = page.evaluate(
            """() => {
              const norm = s => (s||'').replace(/\\s+/g,' ').trim();
              const link = document.querySelector('a[data-qa^="resume-card-link-"]');
              const btn = document.querySelector('button[data-qa^="resume-update-button"]');
              const toast = norm(document.body.innerText).match(/резюме поднято[^\\n]*/i);
              return {
                resumeText: link ? norm(link.innerText).slice(0, 120) : null,
                btnDisabled: btn ? !!btn.disabled : null,
                toast: toast ? toast[0].slice(0, 120) : null
              };
            }"""
        )
        out["after"] = after
        bt = (before.get("resumeText") or "")
        at = (after.get("resumeText") or "")
        # Подтверждение успеха: либо дата стала «сегодня/только что», либо появился
        # текст кулдауна «Поднять вручную можно ...» — hh показывает его только после поднятия.
        cooldown = "поднять вручную можно" in at.lower()
        out["cooldownText"] = at if cooldown else None
        out["bumped"] = bool(at) and at != bt and (
            cooldown or "обновлено сегодня" in at.lower() or "только что" in at.lower()
        )
    except Exception as e:
        out["error"] = f"runtime failure: {e}"
    finally:
        s.close()
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
