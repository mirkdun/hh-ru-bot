#!/usr/bin/env python3
"""Ждёт решения капчи на уже открытой странице отклика (без перезагрузки)."""
import json
import sys
import time

sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
from bot import respond as respond_mod

WAIT = int(sys.argv[1]) if len(sys.argv) > 1 else 480

s = HhSession()
pages = [pg for pg in s.context.pages if "hh.ru" in pg.url]
page = None
for pg in pages:
    if "vacancy_response" in pg.url:
        page = pg
        break
if page is None:
    # ищем страницу с капча-диалогом
    for pg in pages:
        try:
            st = respond_mod._state(pg) or {}
            if st.get("captcha") or st.get("captchaDialog"):
                page = pg
                break
        except Exception:
            pass
if page is None:
    print(json.dumps({"status": "no_page", "urls": [pg.url for pg in pages]}, ensure_ascii=False))
    s.close()
    sys.exit(0)

print("watching:", page.url[:90], flush=True)
deadline = time.time() + WAIT
while time.time() < deadline:
    try:
        st = respond_mod._state(page) or {}
    except Exception as e:
        st = {"error": str(e)}
    if st.get("already") or st.get("sent"):
        print(json.dumps({"status": "ok", "detail": "sent after captcha", "url": st.get("url")}, ensure_ascii=False), flush=True)
        s.close()
        sys.exit(0)
    if not (st.get("captcha") or st.get("captchaDialog")):
        print(json.dumps({"status": "captcha_gone", "url": st.get("url"), "onResp": st.get("onResp"), "already": st.get("already"), "sent": st.get("sent")}, ensure_ascii=False), flush=True)
        s.close()
        sys.exit(0)
    time.sleep(5)
print(json.dumps({"status": "captcha_timeout"}, ensure_ascii=False), flush=True)
s.close()
