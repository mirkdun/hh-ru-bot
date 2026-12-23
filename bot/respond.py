"""Действия, требующие авторизации: резюме, отклики, отправка отклика."""
import random
import time

RESUMES_JS = r"""
async () => {
  const r = await fetch('/applicant/resumes', {headers: {'Accept':'text/html'}});
  const html = await r.text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const out = [];
  doc.querySelectorAll('a[href*="/resume/"]').forEach(a => {
    const m = a.href.match(/\/resume\/([0-9a-f]{32})/);
    if (m && !out.find(x => x.hash === m[1])) {
      out.push({hash: m[1], text: (a.innerText || '').trim().slice(0, 200)});
    }
  });
  return {status: r.status, resumes: out, len: html.length};
}
"""

NEGOTIATIONS_JS = r"""
async ({page}) => {
  const r = await fetch('/applicant/negotiations?page=' + page, {headers: {'Accept':'text/html'}});
  const html = await r.text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const tpl = doc.querySelector('template#HH-Lux-InitialState');
  if (!tpl) return {error: 'no_template', status: r.status, len: html.length};
  const decoded = tpl.innerHTML
    .replace(/&quot;/g,'"').replace(/&#34;/g,'"').replace(/&amp;/g,'&')
    .replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&#39;/g,"'").replace(/&apos;/g,"'");
  let data;
  try { data = JSON.parse(decoded); } catch(e) { return {error: 'json', detail: e.message}; }
  const an = data.applicantNegotiations;
  if (!an) return {error: 'no_applicantNegotiations', keys: Object.keys(data).slice(0,20)};
  const topics = an.topicList || [];
  return {
    vacancyIds: topics.map(t => t.vacancyId).filter(Boolean),
    total: an.total || topics.length,
    page: an.page || page,
    pages: an.pages || 1
  };
}
"""

STATE_JS = r"""
() => {
  const norm = (document.body.innerText || '').replace(/\u00a0/g, ' ');
  const low = norm.toLowerCase();
  const q = sel => !!document.querySelector(sel);
  const w = document.querySelector('[data-qa="hidden-resume-warning"]');
  let warnVisible = false;
  if (w) {
    const cs = getComputedStyle(w);
    warnVisible = w.offsetHeight > 0 && cs.maxHeight !== '0px' && cs.display !== 'none';
  }
  const sub = document.querySelector('[data-qa="vacancy-response-submit-popup"]')
           || document.querySelector('button[type="submit"]');
  function qText(el) {
    let node = el;
    for (let d = 0; d < 6 && node; d++) {
      node = node.parentElement;
      if (!node) break;
      const t = (node.innerText || '').replace(/\u00a0/g, ' ').trim();
      if (t && t.length > 10 && t.length < 500 && t.includes('?')) return t.slice(0, 300);
    }
    return '';
  }
  const tasks = [...document.querySelectorAll('input[name^="task_"], textarea[name^="task_"]')]
    .map(e => ({
      name: e.name,
      kind: e.type === 'radio' ? 'radio' : (e.type === 'checkbox' ? 'checkbox' : 'text'),
      tag: e.tagName,
      visible: !!(e.offsetWidth || e.offsetHeight),
      question: qText(e)
    }));
  const dlgText = [...document.querySelectorAll('[role=dialog]')]
    .map(d => (d.innerText || '').replace(/\u00a0/g, ' ')).join(' ');
  const captchaDialog = /капч|captcha|не робот/i.test(dlgText);
  return {
    url: location.href,
    already: low.includes('вы откликнулись'),
    sent: low.includes('отклик отправлен') || low.includes('ваш отклик'),
    settingsVisible: warnVisible,
    captcha: low.includes('captcha') || low.includes('я не робот') || low.includes('подтвердите, что вы не робот'),
    captchaDialog,
    toggle: q('[data-qa="vacancy-response-letter-toggle"]'),
    letterTa: q('[data-qa="vacancy-response-popup-form-letter-input"]'),
    submit: !!sub,
    submitDisabled: sub ? !!(sub.disabled || sub.getAttribute('aria-disabled') === 'true') : null,
    tasks,
    onResp: location.href.includes('vacancy_response'),
    snippet: norm.slice(0, 1200)
  };
}
"""


def _sleep(base, spread):
    time.sleep(base + random.uniform(0, spread))


def get_resumes(page):
    return page.evaluate(RESUMES_JS)


def get_negotiation_ids(page, max_pages=15):
    ids = set()
    total = None
    for p in range(max_pages):
        try:
            res = page.evaluate(NEGOTIATIONS_JS, {"page": p})
        except Exception as e:
            return ids, {"error": str(e)}
        if res.get("error"):
            return ids, res
        vids = [str(x) for x in (res.get("vacancyIds") or [])]
        total = res.get("total")
        ids.update(vids)
        if not vids or (total and len(ids) >= total):
            break
        _sleep(0.6, 0.6)
    return ids, {"ok": True, "count": len(ids), "total": total}


def _body_text(page):
    try:
        return page.evaluate("() => (document.body.innerText || '').replace(/\\u00a0/g,' ')")
    except Exception:
        return ""


def _state(page):
    try:
        return page.evaluate(STATE_JS)
    except Exception as e:
        return {"error": str(e)}


def _fill_native(page, selector, text):
    return page.evaluate(
        """([sel, text]) => {
            const el = document.querySelector(sel);
            if (!el) return false;
            const proto = el.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
            setter.call(el, text);
            el.dispatchEvent(new Event('input', {bubbles: true}));
            el.dispatchEvent(new Event('change', {bubbles: true}));
            return true;
        }""",
        [selector, text],
    )


def _answer_for(question, answers):
    q = (question or "").lower()
    if any(w in q for w in ("зарплат", "заработн", "ожидан", "доход")):
        return answers.get("salary") or answers.get("default", "")
    return answers.get("default", "")


def _open_via_vacancy_page(page, vacancy_id, timeout_ms=30000):
    """Открыть форму через кнопку вакансии и подтвердить foreign/relocation warning, если он есть."""
    try:
        page.goto(f"https://hh.ru/vacancy/{vacancy_id}", wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(2500)
        try:
            cookie = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
            if cookie:
                cookie.click(timeout=1200)
                page.wait_for_timeout(500)
        except Exception:
            pass
        def first_visible(selector):
            for el in page.query_selector_all(selector):
                try:
                    if el.is_visible():
                        return el
                except Exception:
                    pass
            return None

        link = first_visible('[data-qa="vacancy-response-link-top"]')
        if not link:
            return False, "response link not found on vacancy page"
        link.click(timeout=5000)
        page.wait_for_timeout(2200)
        confirm = first_visible('button[data-qa="relocation-warning-confirm"]')
        if confirm:
            confirm.click(timeout=5000)
            page.wait_for_timeout(1800)
            # hh закрывает warning без перехода: после подтверждения нужно повторно нажать «Откликнуться»
            if "/vacancy/" in page.url:
                link = first_visible('[data-qa="vacancy-response-link-top"]')
                if link:
                    link.click(timeout=5000)
                    page.wait_for_timeout(3500)
        return True, ""
    except Exception as e:
        return False, str(e)[:180]


def respond(page, vacancy_id, resume_hash, letter, answers=None, timeout_ms=30000, employer_id=None):
    """Отклик на вакансию через веб-форму. Возвращает dict со статусом."""
    answers = answers or {}
    url = f"https://hh.ru/applicant/vacancy_response?vacancyId={vacancy_id}&resumeHash={resume_hash}"
    if employer_id:
        url += f"&employerId={employer_id}"
    url += "&hhtmFrom=vacancy"
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    except Exception as e:
        return {"status": "error", "detail": f"goto: {e}"}

    # ждём прогрузки формы (SPA дорисовывает блоки)
    st = None
    for attempt in range(3):
        page.wait_for_timeout(3000 if attempt == 0 else 2500)
        st = _state(page)
        if st.get("error"):
            return {"status": "error", "detail": st["error"]}
        # считаем страницу готовой, если есть хоть один маркер формы/статуса
        if (st.get("onResp") and (st.get("submit") or st.get("already") or st.get("toggle") or st.get("letterTa") or st.get("settingsVisible"))) \
           or st.get("already") or not st.get("onResp"):
            break
    if st is None:
        return {"status": "error", "detail": "no state"}

    if not st.get("onResp"):
        if st.get("already"):
            return {"status": "already", "detail": "redirected, already responded"}
        opened, open_detail = _open_via_vacancy_page(page, vacancy_id, timeout_ms=timeout_ms)
        if opened:
            for attempt in range(3):
                page.wait_for_timeout(2500)
                st = _state(page)
                if st.get("error"):
                    return {"status": "error", "detail": st["error"]}
                if st.get("onResp") or st.get("already"):
                    break
        if not st.get("onResp"):
            suffix = f"; vacancy-page open failed: {open_detail}" if open_detail else ""
            return {"status": "no_form", "detail": f"redirected to {st.get('url','')[:80]}{suffix}"}

    if st.get("already"):
        return {"status": "already", "detail": "already responded"}

    if st.get("captcha"):
        return {"status": "captcha", "detail": "captcha detected"}

    # Реально видимое предупреждение о видимости резюме (свёрнутый блок не считаем)
    if st.get("settingsVisible"):
        return {"status": "settings_prompt", "detail": "resume visibility warning visible"}

    if st.get("submitDisabled"):
        return {"status": "blocked_submit", "detail": "submit button disabled"}

    # Вопросы работодателя: radio/checkbox не угадываем — пропускаем
    visible_tasks = [t for t in (st.get("tasks") or []) if t.get("visible")]
    choice_tasks = [t for t in visible_tasks if t.get("kind") in ("radio", "checkbox")]
    if choice_tasks:
        return {"status": "questions_choice", "detail": f"radio/checkbox questions: {len(choice_tasks)}"}

    # Письмо
    try:
        if st.get("toggle"):
            page.click('[data-qa="vacancy-response-letter-toggle"]', timeout=4000)
            page.wait_for_timeout(700)
            st = _state(page) or st
        if letter:
            try:
                page.wait_for_selector('[data-qa="vacancy-response-popup-form-letter-input"]', timeout=5000)
            except Exception:
                pass
    except Exception as e:
        return {"status": "error", "detail": f"letter toggle: {e}"}

    if letter:
        ok = _fill_native(page, '[data-qa="vacancy-response-popup-form-letter-input"]', letter)
        if not ok:
            # поле письма могло не открыться — не критично, если письмо необязательно
            pass

    # Текстовые ответы на вопросы работодателя
    text_tasks = [t for t in visible_tasks if t.get("kind") == "text"]
    answered = []
    for t in text_tasks:
        ans = _answer_for(t.get("question"), answers)
        if not ans:
            continue
        sel = f'textarea[name="{t["name"]}"], input[name="{t["name"]}"]'
        done = page.evaluate(
            """([sel, text]) => {
                const el = document.querySelector(sel);
                if (!el) return false;
                const proto = el.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
                const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
                setter.call(el, text);
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
                return true;
            }""",
            [sel, ans],
        )
        answered.append({"name": t["name"], "question": (t.get("question") or "")[:120], "answer": ans[:80], "filled": bool(done)})

    # Отправить
    try:
        btn = page.query_selector('[data-qa="vacancy-response-submit-popup"]') or page.query_selector('button[type="submit"]')
        if not btn:
            return {"status": "error", "detail": "submit button not found"}
        btn.click()
        page.wait_for_timeout(3000)
    except Exception as e:
        return {"status": "error", "detail": f"submit: {e}", "answered": answered}

    after = _state(page) or {}
    low_after = (after.get("snippet") or "").lower()
    if after.get("captcha") or after.get("captchaDialog"):
        return {"status": "captcha_required", "detail": "captcha after submit", "answered": answered}
    if after.get("already") or after.get("sent") or "вы откликнулись" in low_after:
        return {"status": "ok", "detail": "sent", "answered": answered}
    if not after.get("onResp"):
        # редирект со страницы отклика — вероятно успех
        try:
            body = _body_text(page)
        except Exception:
            body = ""
        if "вы откликнулись" in body.replace("\xa0", " ").lower():
            return {"status": "ok", "detail": "sent (redirect)", "answered": answered}
        return {"status": "uncertain", "detail": "redirected after submit", "answered": answered}
    return {"status": "uncertain", "detail": "no confirmation after submit", "answered": answered}
