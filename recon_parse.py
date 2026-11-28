import re, json, html
raw = open('samples/vacancy.html', encoding='utf-8').read()
m = re.search(r'<template[^>]*id="HH-Lux-InitialState"[^>]*>(.*?)</template>', raw, re.S)
print("template:", bool(m))
content = m.group(1)
print("raw content head:", content[:200])
decoded = html.unescape(content)
print("decoded head:", decoded[:200])
try:
    data = json.loads(decoded)
    print("JSON OK, top keys:", list(data.keys())[:20])
    # find vacancyView
    def find(obj, key, path=""):
        if isinstance(obj, dict):
            for k,v in obj.items():
                if k==key: print("FOUND", key, "at", path+"/"+k, type(v))
                find(v, key, path+"/"+k)
        elif isinstance(obj, list):
            for i,v in enumerate(obj[:5]): find(v, key, path+f"[{i}]")
    find(data, "vacancyView")
except Exception as e:
    print("JSON fail:", e)
