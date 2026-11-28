from bot.session import HhSession
import json, time
items = {str(it.get('id') or it.get('vacancy_id')): it for it in json.load(open('out/approved_personal.json'))}
H = "be85e523ff0f84f85d0039ed1f6f5238573166"
JOBS = {"138603919": ["Java Script Object Notation", "все вышеперечисленное", "ssh"],
        "129947738": ["Да, конечно", "Более 3-х лет"]}
SELECT_JS = open('out/select_js.txt').read() if False else None
SEL = """
(patterns) => {
  const norm = t => (t||'').replace(/\\u00a0/g,' ').replace(/\\s+/g,' ').trim();
  const pats = patterns.map(p => new RegExp(p, 'i'));
  const inputs = [...document.querySelectorAll('input[type=radio][name^="task_"], input[type=checkbox][name^="task_"]')];
  const picked = [];
  inputs.forEach(inp => {
    let lt='';
    if(inp.id){const l=document.querySelector(`label[for="${CSS.escape(inp.id)}"]`); if(l) lt=norm(l.innerText);}
    if(!lt){const pl=inp.closest('label'); if(pl) lt=norm(pl.innerText);}
    if(!lt) lt=norm(inp.value);
    if(pats.some(p=>p.test(lt))){
      let t=inp;
      if(inp.id){const l=document.querySelector(`label[for="${CSS.escape(inp.id)}"]`); if(l) t=l;}
      else{const pl=inp.closest('label'); if(pl) t=pl;}
      if(!inp.checked) t.click();
      picked.push(lt.slice(0,35));
    }
  });
  return picked;
}
"""
s=HhSession(); page=s.page
res={}
for vid,patterns in JOBS.items():
    try:
        page.goto(f"https://hh.ru/applicant/vacancy_response?vacancyId={vid}&resumeHash={H}", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_selector('[data-qa="vacancy-response-letter-toggle"]', timeout=25000)
        try: page.click('button[data-qa="cookies-policy-informer-accept"]', timeout=2000); time.sleep(0.4)
        except Exception: pass
        p1=page.evaluate(SEL, patterns)
        page.click('[data-qa="vacancy-response-letter-toggle"]', timeout=10000)
        # textarea письма: data-qa или первый видимый textarea не-task
        page.wait_for_timeout(1500)
        ta_sel = 'textarea[data-qa="vacancy-response-popup-form-letter-input"]'
        if not page.query_selector(ta_sel):
            ta_sel = 'textarea:not([name^="task_"])'
        page.wait_for_selector(ta_sel, timeout=10000)
        page.evaluate("""([letter, sel]) => {
          const ta=document.querySelector(sel);
          const setter=Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set;
          setter.call(ta, letter); ta.dispatchEvent(new Event('input',{bubbles:true}));
        }""", [items[vid]['letter'], ta_sel])
        time.sleep(0.8)
        p2=page.evaluate(SEL, patterns)
        page.click('[data-qa="vacancy-response-submit-popup"]', timeout=10000)
        time.sleep(5)
        v=page.evaluate("""() => { const t=(document.body.innerText||'').replace(/\\u00a0/g,' '); return {captcha:/капч|captcha|не робот/i.test(t), already:/Вы откликнулись|отклик отправлен|Ваш отклик|уже откликались/i.test(t), url:location.href}; }""")
        print(vid,"p1:",p1,"p2:",p2,"->",{k:v[k] for k in('captcha','already')},v['url'][:55],flush=True)
        res[vid]={"p1":p1,"p2":p2,"verify":v}
    except Exception as e:
        print(vid,"ERR",str(e)[:160],flush=True); res[vid]={"error":str(e)[:160]}
    time.sleep(2)
json.dump(res, open('out/choice_results3.json','w'), ensure_ascii=False, indent=1)
print("DONE",flush=True)
s.close()
