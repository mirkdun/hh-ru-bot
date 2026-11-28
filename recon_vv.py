import re, json, html
raw = open('samples/vacancy.html', encoding='utf-8').read()
m = re.search(r'<template[^>]*id="HH-Lux-InitialState"[^>]*>(.*?)</template>', raw, re.S)
data = json.loads(html.unescape(m.group(1)))
vv = data["vacancyView"]
print("keys:", sorted(vv.keys()))
for k in ["name","compensation","company","description","area","publishedDate","creationDate","employer","salary","alternateUrl","id"]:
    v = vv.get(k)
    if isinstance(v,(dict,list)):
        print(k, "=>", json.dumps(v, ensure_ascii=False)[:300])
    else:
        print(k, "=>", str(v)[:200])
