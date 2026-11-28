import re, json, html
raw = open('samples/vacancy.html', encoding='utf-8').read()
m = re.search(r'<template[^>]*id="HH-Lux-InitialState"[^>]*>(.*?)</template>', raw, re.S)
data = json.loads(html.unescape(m.group(1)))
vf = data["vacancyView"]["vacancyFull"]
v = vf["vacancy"]
print("type:", type(v))
if isinstance(v, dict):
    print("keys:", sorted(v.keys()))
    for k in ["name","compensation","company","description","area","publishedDate","creationDate","employer","alternateUrl","id"]:
        val = v.get(k)
        if isinstance(val,(dict,list)):
            print("\n",k, "=>", json.dumps(val, ensure_ascii=False)[:400])
        else:
            print("\n",k, "=>", str(val)[:200])
