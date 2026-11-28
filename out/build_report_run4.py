import json, sys, os
sys.path.insert(0,'.')
from bot import report as report_mod
out='out'; today='2026-11-26'
app=json.load(open(f'{out}/approved_run4.json',encoding='utf-8'))
letters={str(x['id']):x['letter'] for x in app}
names={str(x['id']):x.get('name','') for x in app}
comp={str(x['id']):x.get('company','') for x in app}
# финальные итоги run4: 7 откликов, 3 уже были
APPLIED = ["139825913","139857706","139729040","139739455","139763231","139827896","139861095"]
ALREADY = ["139803174","139760644","139799984"]
applied=[]; skipped=[]
for vid in APPLIED:
    applied.append({'id':vid,'name':names.get(vid,''),'company':comp.get(vid,''),'letter':letters.get(vid,'')})
for vid in ALREADY:
    skipped.append({'id':vid,'name':names.get(vid,''),'company':comp.get(vid,''),'reason':'уже был отклик (переговоры)'})
# примечательные отсеянные кандидаты выборки
extra = [
 ('139530743','Ozon','TS/C# стек — не профиль','стек'),
 ('139838000','X5 Group','Python — не профиль','стек'),
 ('139774663','Альфа-Банк','3-й отклик в компанию (лимит)','лимит компании'),
 ('139814113','GB Agency','удалёнка только из СНГ, РФ не подходит','география'),
 ('139806227','Ozon','juniор','уровень'),
]
for vid,nm,rs,_ in extra:
    skipped.append({'id':vid,'name':nm,'company':'','reason':rs})
meta={'period_days':7,'queries':4,'total_candidates':153,'new_candidates':130,'limit':10}
path=report_mod.write_report(report_mod.report_path(out,'Елагин',today), applied, skipped, meta)
print('written:', path)
