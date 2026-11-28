"""Same-origin fetch с вкладки hh.ru: поиск вакансий и чтение карточки."""
import json
import random
import time

SEARCH_JS = r"""
async ({url}) => {
  const r = await fetch(url, {headers: {'Accept':'text/html'}});
  const html = await r.text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const items = [...doc.querySelectorAll('article[data-qa="vacancy-serp__vacancy"]')];
  const out = [];
  for (const it of items) {
    const titleA = it.querySelector('a[data-qa="serp-item__title"]');
    const idDiv = it.querySelector('[id]');
    const emp = it.querySelector('[data-qa="vacancy-serp__vacancy-employer"]');
    const addr = it.querySelector('[data-qa="vacancy-serp__vacancy-address"]');
    const comp = it.querySelector('[class*="compensation-labels"]');
    const exp = it.querySelector('[data-qa^="vacancy-serp__vacancy-work-experience"]');
    const m = titleA ? titleA.href.match(/vacancy\/(\d+)/) : null;
    out.push({
      id: idDiv ? String(idDiv.id) : (m ? m[1] : null),
      title: titleA ? titleA.innerText.trim() : null,
      url: titleA ? titleA.href.split('?')[0] : null,
      employer: emp ? emp.innerText.trim() : null,
      address: addr ? addr.innerText.trim() : null,
      salaryHint: comp ? comp.innerText.trim().replace(/\s+/g,' ') : null,
      experience: exp ? exp.innerText.trim() : null
    });
  }
  return {status: r.status, count: out.length, items: out};
}
"""

VACANCY_JS = r"""
async ({id}) => {
  const r = await fetch('/vacancy/' + id, {headers: {'Accept':'text/html'}});
  const html = await r.text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const tpl = doc.querySelector('template#HH-Lux-InitialState');
  if (!tpl) return {error: 'no_template', status: r.status, title: doc.title, len: html.length};
  const txt = tpl.innerHTML;
  const decoded = txt
    .replace(/&quot;/g,'"').replace(/&#34;/g,'"').replace(/&amp;/g,'&')
    .replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&#39;/g,"'").replace(/&apos;/g,"'");
  let data;
  try { data = JSON.parse(decoded); } catch(e) { return {error: 'json', detail: e.message}; }
  const v = data && data.vacancyView && data.vacancyView.vacancyFull && data.vacancyView.vacancyFull.vacancy;
  if (!v) return {error: 'no_vacancy', keys: data ? Object.keys(data).slice(0,12) : null};
  const strip = s => s ? s.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim() : null;
  const comp = v.compensation || {};
  return {
    id: v.vacancyId, name: v.name,
    company: v.company ? v.company.name : null,
    companyId: v.company ? v.company.id : null,
    compensation: {
      from: comp.from ?? null, to: comp.to ?? null,
      currency: comp.currencyCode ?? null, gross: comp.gross ?? null,
      noCompensation: comp.noCompensation ?? null
    },
    area: v.area ? v.area.name : null,
    regionId: v.area ? v.area.regionId : null,
    publicationTimeIso: v.publicationTimeIso,
    workExperience: v.workExperience, employmentForm: v.employmentForm,
    workFormats: v.workFormats, keySkills: v.keySkills,
    address: v.address ? (v.address.raw || null) : null,
    description: strip(v.description),
    url: 'https://hh.ru/vacancy/' + v.vacancyId
  };
}
"""


def _sleep(base, spread):
    time.sleep(base + random.uniform(0, spread))


def search_page(page, query, area=None, page_num=0, work_format=None, items=20, period_days=7):
    from urllib.parse import quote
    url = (
        f"/search/vacancy?text={quote(query)}&search_field=name"
        f"&search_period={period_days}&order_by=publication_time"
        f"&items_on_page={items}&page={page_num}"
    )
    if area is not None:
        url += f"&area={area}"
    if work_format:
        url += f"&work_format={work_format}"
    last_err = None
    for attempt in range(3):
        try:
            res = page.evaluate(SEARCH_JS, {"url": url})
            if isinstance(res, dict) and res.get("items") is not None:
                return res["items"]
            last_err = f"bad result: {str(res)[:200]}"
        except Exception as e:
            last_err = str(e)
        _sleep(1.0, 1.0)
    raise RuntimeError(f"search failed: {last_err}")


def vacancy_details(page, vacancy_id, retries=3):
    """Возвращает dict с данными вакансии или {'error': ...}."""
    last = None
    for attempt in range(retries):
        try:
            res = page.evaluate(VACANCY_JS, {"id": str(vacancy_id)})
        except Exception as e:
            last = {"error": "exception", "detail": str(e)}
            _sleep(0.8, 0.7)
            continue
        if isinstance(res, dict):
            if res.get("error") == "no_template" and res.get("status") == 200:
                # возможна антибот-пустышка
                last = res
                _sleep(0.6 + 0.3 * attempt, 0.6)
                continue
            if res.get("error"):
                last = res
                _sleep(0.6 + 0.3 * attempt, 0.6)
                continue
            return res
        last = {"error": "bad_result", "detail": str(res)[:200]}
        _sleep(0.8, 0.7)
    return last or {"error": "unknown"}
