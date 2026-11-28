from bot.session import HhSession
import json, time
items = {str(it.get('id') or it.get('vacancy_id')): it for it in json.load(open('out/approved_personal.json'))}
H = "be85e523ff0f84f85d0039ed1f6f5238573166"
JOBS = {"138603919": ["Java Script Object Notation", "все вышеперечисленное", "ssh"],
        "129947738": ["Да, конечно", "Более 3-х лет"]}
SELECT_JS = """
(patterns) => {
  const norm = t => (t||'').replace(/\\u00a0/g,' ').replace(/\\s+/g,' ').trim();
  const pats = patterns.map(p => new RegExp(p, 'i'));
  const inputs = [...document.querySelectorAll('input[type=radio][name^="task_"], input[type=checkbox][name^="task_"]')];
  const picked = [];
  inputs.forEach(inp => {
    let labelText = '';
    if (inp.id) { const l = document.querySelector(`label[for="${CSS.escape(inp.id)}"]`); if (l) labelText = norm(l.innerText); }
    if (!labelText) { const pl = inp.closest('label'); if (pl) labelText = norm(pl.innerText); }
    if (!labelText) labelText = norm(inp.value);
    const hit = pats.some(p => p.test(labelText));
    if (hit) {
      let target = inp;
      if (inp.id) { const l = document.querySelector(`label[for="${CSS.escape(inp.id)}"]`); if (l) target = l; }
      else { const pl = inp.closest('label'); if (pl) target = pl; }
      if (!inp.checked) { target.click(); }
      picked.push(labelText.slice(0,40));
    }
  });
  return picked;
}
"""
s = HhSession(); page = s.page
results = {}
for vid, patterns in JOBS.items():
    try:
        page.goto(f"https://hh.ru/applicant/vacancy_response?vacancyId={vid}&resumeHash={H}", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_selector('button[data-qa="vacancy-response-letter-toggle"]', timeout=25000)
        try: page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=2500); time.sleep(0.5)
        except Exception: pass
        p1 = page.evaluate(SELECT_JS, patterns)
        # открыть письмо
        page.click('button[data-qa="vacancy-response-letter-toggle"]', timeout=10000)
        page.wait_for_selector('textarea[data-qa="vacancy-response-popup-form-letter-input"]', timeout=15000)
        page.evaluate("""(letter) => {
          const ta = document.querySelector('textarea[data-qa="vacancy-response-popup-form-letter-input"]');
          const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
          setter.call(ta, letter); ta.dispatchEvent(new Event('input', {bubbles:true}));
        }""", items[vid]['letter'])
        time.sleep(0.8)
        # перепроверить ответы (могли сброситься)
        p2 = page.evaluate(SELECT_JS, patterns)
        # submit
        page.click('button[data-qa="vacancy-response-submit-popup"], button[type=submit]', timeout=10000)
        time.sleep(5)
        v = page.evaluate("""() => { const t=(document.body.innerText||'').replace(/\\u00a0/g,' '); return {captcha:/капч|captcha|не робот/i.test(t), already:/Вы откликнулись|отклик отправлен|Ваш отклик|уже откликались/i.test(t), url:location.href}; }""")
        print(vid, "picked1:", p1, "picked2:", p2, "->", {k:v[k] for k in ('captcha','already')}, v['url'][:60], flush=True)
        results[vid] = {"picked1": p1, "picked2": p2, "verify": v}
    except Exception as e:
        print(vid, "ERR", str(e)[:160], flush=True); results[vid] = {"error": str(e)[:160]}
    time.sleep(2)
json.dump(results, open('out/choice_results2.json','w'), ensure_ascii=False, indent=1)
print("DONE", flush=True)
s.close()
