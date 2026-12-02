# -*- coding: utf-8 -*-
import urllib.parse, urllib.request, time

def t(raw):
    url = "https://export.arxiv.org/api/query?" + raw
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'curl/8.4.0'})
        with urllib.request.urlopen(req, timeout=45) as r:
            b = r.read(120)
        print("%-46s 200 %s" % (raw[:46], b[:60]))
    except Exception as e:
        print("%-46s ERR %r" % (raw[:46], e))

for raw in [
    "search_query=all:electron&max_results=1",
    "search_query=all%3Aelectron&max_results=1",
    "search_query=ti:electron&max_results=1",
    "search_query=all:LuSh&max_results=1",
    "search_query=all:lush&max_results=1",
    "search_query=all:LuSh-NeRF&max_results=1",
    "search_query=all:%22skin+tone%22&max_results=1",
    "search_query=all:diffusion&start=0&max_results=1",
    "search_query=all:diffusion&max_results=1&sortBy=relevance",
]:
    t(raw)
    time.sleep(3)
