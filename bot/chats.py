"""Чтение чатов hh.ru и отправка ответов."""
import json
import time

THREAD_JS = r"""
() => {
  const msgs = [...document.querySelectorAll('[data-qa*="message"]')]
    .map(el => {
      const cls = (el.className||'').toString();
      const own = /own|mine|outgoing|self/i.test(cls);
      const txt = (el.innerText||'').replace(/\u00a0/g,' ').trim().replace(/\n+/g,' | ').slice(0,400);
      return txt ? {own, cls: cls.slice(0,80), txt} : null;
    }).filter(Boolean);
  // дедуп соседних одинаковых
  const uniq = [];
  for (const m of msgs) { if (!uniq.length || uniq[uniq.length-1].txt !== m.txt) uniq.push(m); }
  const tail = uniq.slice(-8);
  return {count: uniq.length, tail, url: location.href};
}
"""

def get_thread(page):
    try:
        return page.evaluate(THREAD_JS)
    except Exception as e:
        return {"error": str(e)}

def list_chats(page):
    """Все чаты из сайдбара (со скроллом)."""
    out = {}
    page.goto("https://hh.ru/chat", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3500)
    try:
        page.evaluate("() => { [...document.querySelectorAll('input[type=checkbox]')].forEach(cb => { if (cb.checked) cb.click(); }); }")
        page.wait_for_timeout(1200)
    except Exception:
        pass
    stale = 0
    for _ in range(15):
        links = page.evaluate("""() => {
          const map = new Map();
          document.querySelectorAll('a[href*="/chat/"]').forEach(a => {
            const m = (a.getAttribute('href')||'').match(/\\/chat\\/(\\d+)/);
            if (m && !map.has(m[1])) map.set(m[1], (a.innerText||'').replace(/\\u00a0/g,' ').trim().slice(0,150));
          });
          return [...map.entries()].map(([id,t]) => ({id, t}));
        }""")
        for l in links:
            if l["id"] not in out:
                out[l["id"]] = l["t"]
        # скролл контейнера
        before = len(out)
        page.evaluate("""() => {
          const c = document.querySelector('.magritte-scroll-container___QzFOQ_1-1-1, [class*="chats"]');
          const els = [...document.querySelectorAll('div')].filter(el => el.scrollHeight > el.clientHeight + 50 && el.querySelector('a[href*="/chat/"]'));
          (els[0] || c || document.scrollingElement).scrollTop = 99999;
        }""")
        page.wait_for_timeout(900)
        if len(out) == before:
            stale += 1
            if stale >= 3:
                break
        else:
            stale = 0
    return [{"id": k, "preview": v} for k, v in out.items()]

def send_message(page, chat_id, text):
    page.goto(f"https://hh.ru/chat/{chat_id}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)
    ta = page.query_selector('textarea[data-qa="text-input"]')
    if not ta:
        return {"ok": False, "detail": "no input"}
    ta.click()
    page.wait_for_timeout(300)
    # ввод текста
    ta.fill(text)
    page.wait_for_timeout(500)
    # отправка: Enter или кнопка
    sent = False
    try:
        btn = page.query_selector('button[data-qa*="send"], button[aria-label*="тправ"], button[class*="send"]')
        if btn:
            btn.click()
            sent = True
    except Exception:
        pass
    if not sent:
        ta.press("Enter")
    page.wait_for_timeout(2000)
    # проверка: текст появился в треде
    th = get_thread(page)
    tail_txt = " ".join(m["txt"] for m in (th.get("tail") or []))
    return {"ok": text[:40] in tail_txt or text[:40].lower() in tail_txt.lower(), "tail": (th.get("tail") or [])[-2:]}
