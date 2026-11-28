#!/usr/bin/env python3
import json, os, sys
from datetime import datetime
sys.path.insert(0,"/home/ubuntu/hh_bot")
from bot import report as report_mod
OUT="/home/ubuntu/hh_bot/out"
def load(f):
    try: return json.load(open(os.path.join(OUT,f),encoding="utf-8"))
    except: return []
cand={str(v.get("id") or v.get("vacancyId")):v for v in json.load(open(os.path.join(OUT,"candidates.json"),encoding="utf-8"))["candidates"]}
for v in load("gph_details.json"):
    cand.setdefault(str(v.get("id")),v)
# собрать все approved файлы дня
appr={}
for f in ["approved_run5.json","approved_run5b.json","approved_run6.json","approved_run7.json","approved_run7b.json","approved_gph.json","approved_gph2.json"]:
    for x in load(f):
        appr[str(x["id"])]=x
APPLIED_ORDER=[]
# run5 morning: 3 sent; run6 evening: 2; run7: 10; gph: convergent, qaa, bell x2
# берём известные id отправленных из respond-логов
import re
sent=set()
for lf in ["respond_run5.log","respond_run6.log","respond_run7.log","respond_run7b.log","respond_gph.log","respond_gph2.log"]:
    try:
        txt=open(os.path.join(OUT,lf),encoding="utf-8",errors="replace").read()
        for m in re.finditer(r'\[(\d+)/\d+\] (\d{7,10}) (.+?) -> (ok|already)',txt):
            if m.group(3)=='ok': sent.add(m.group(2))
    except FileNotFoundError: pass
# Bell x2 - ручные отклики пользователя с добавленными письмами
sent.add('138763218'); sent.add('139779760')
print("sent ids:",sorted(sent))
applied=[]
for vid in sorted(sent):
    v=cand.get(vid) or appr.get(vid) or {}
    item=dict(v)
    item['id']=vid
    if vid in appr: item['letter']=appr[vid].get('letter','')
    item.setdefault('url',f'https://hh.ru/vacancy/{vid}')
    applied.append(item)
meta={"Дата":"2026-11-28","Откликов отправлено":len(applied),
"Примечание":"Сводный отчёт за день: утренний, вечерний и ИП/ГПХ прогоны. Bell Integrator x2 — ручные отклики пользователя, сопроводительные письма добавлены ботом."}
path=os.path.join(OUT,"Отклики_hh_Владимир_Елагин_2026-11-28.xlsx")
report_mod.write_report(path,applied,[],meta)
print("written",path,len(applied))
