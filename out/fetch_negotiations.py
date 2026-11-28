"""Получить отклики за последние ~36 часов с датами и работодателями."""
import sys, json, re
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

JS = r"""
async ({page}) => {
  const out = [];
  for (let p = 0; p < 6; p++) {
    const r = await fetch('/applicant/negotiations?page=' + p, {headers: {'Accept':'text/html'}});
    const html = await r.text();
    const doc = new DOMParser().parseFromString(html, 'text/html');
    const tpl = doc.querySelector('template#HH-Lux-InitialState');
    if (!tpl) { out.push({error:'no_template', page:p}); break; }
    const decoded = tpl.innerHTML
      .replace(/&quot;/g,'"').replace(/&#34;/g,'"').replace(/&amp;/g,'&')
      .replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&#39;/g,"'").replace(/&apos;/g,"'");
    let data;
    try { data = JSON.parse(decoded); } catch(e) { out.push({error:'json', page:p, detail:e.message}); break; }
    const an = data.applicantNegotiations;
    if (!an) { out.push({error:'no_an', page:p}); break; }
    const topics = an.topicList || [];
    for (const t of topics) {
      out.push({
        vacancyId: t.vacancyId,
        vacancyName: t.vacancyName,
        employerName: t.employer && t.employer.name,
        createdAt: t.creationTime || t.createdAt,
        state: t.state && t.state.name,
        hasChat: !!t.chatId,
        chatId: t.chatId,
        url: t.url || t.vacancyUrl,
      });
    }
    const pages = an.pages || 1;
    if (p + 1 >= pages) break;
  }
  return out;
}
"""

s = HhSession()
page = s.page
page.goto("https://hh.ru/applicant/negotiations", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(3500)
res = page.evaluate(JS, {"page": 0})
json.dump(res, open("/home/ubuntu/hh_bot/out/negotiations_dump.json", "w"), ensure_ascii=False, indent=1)
print("count", len(res))
for r in res[:15]:
    print(json.dumps(r, ensure_ascii=False)[:300])
s.close()
