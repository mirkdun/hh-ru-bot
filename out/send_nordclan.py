"""Ответ рекрутеру Норд Клан + повторное сканирование новых вопросов."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

s = HhSession()
page = s.page
CID = "5807602728"
TEXT = ("Здравствуйте! Конечно, готов. Кратко по резюме: Владимир Елагин, 5 лет в QA. "
        "НИЦ Мосты (2021–2024) — ручное и API-тестирование; Сбербанк, АО ЦПЛ (2024) — senior, банковские системы WAY4/Kafka; "
        "сейчас Ростелеком РТК ИТ — ведущий специалист, UAT/CRM/Camunda. Стек: Java, REST Assured, Selenium/Selenide, JUnit, "
        "PostgreSQL, Kafka, CI/CD. Резюме: https://hh.ru/resume/be85e523ff0f84f85d0039ed1f6f5238573166. "
        "Готов ответить на конкретные вопросы.")

page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=25000)
page.wait_for_timeout(7000)
try:
    btn = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if btn: btn.click(timeout=1500); page.wait_for_timeout(600)
except Exception: pass

ta = page.query_selector('textarea[data-qa="text-input"]')
if not ta:
    print("no_input"); sys.exit(1)
ta.click(); page.wait_for_timeout(300)
page.evaluate("""([sel, val]) => {
  const ta = document.querySelector(sel);
  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
  setter.call(ta, val);
  ta.dispatchEvent(new Event('input', {bubbles: true}));
  ta.dispatchEvent(new Event('change', {bubbles: true}));
}""", ["textarea[data-qa='text-input']", TEXT])
page.wait_for_timeout(600)
ta.press("Enter")
page.wait_for_timeout(4000)

resp = s.context.request.get(
    f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false",
    headers={"Accept": "application/json"})
items = (resp.json().get("chat", {}).get("messages") or {}).get("items", [])
m = items[-1]
own = str(m.get("participantId")) == "160893326"
print("LAST", "OWN" if own else "OTHER", "|", (m.get("text") or "")[:150].replace("\n"," "))
s.close()
