import sys, json, time
sys.path.insert(0,'/home/ubuntu/hh_bot')
from bot.session import HhSession
from bot.fetchers import vacancy_details
s=HhSession(); page=s.page
page.goto("https://hh.ru/applicant/resumes", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(1500)
ids=json.load(open('out/gph_search_ids.json'))
res=[]
for n,vid in enumerate(ids):
    try:
        d=vacancy_details(page,vid)
        if d: res.append(d)
    except Exception as e:
        pass
    if n%20==0: print(n, flush=True)
    time.sleep(0.3)
json.dump(res, open('out/gph_details.json','w',encoding='utf-8'), ensure_ascii=False)
print('fetched', len(res))
s.close()
