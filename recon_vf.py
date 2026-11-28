import re, json, html
raw = open('samples/vacancy.html', encoding='utf-8').read()
m = re.search(r'<template[^>]*id="HH-Lux-InitialState"[^>]*>(.*?)</template>', raw, re.S)
data = json.loads(html.unescape(m.group(1)))
vf = data["vacancyView"]["vacancyFull"]
print("keys:", sorted(vf.keys()))
for k in ["name","compensation","company","description","area","publishedDate","creationDate","employer","alternateUrl","id","brandedDescription"]:
    v = vf.get(k)
    if isinstance(v,(dict,list)):
        print("\n",k, "=>", json.dumps(v, ensure_ascii=False)[:400])
    else:
        print("\n",k, "=>", str(v)[:300])
