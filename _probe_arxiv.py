# -*- coding: utf-8 -*-
import urllib.parse, urllib.request, time

def t(label, url, hdrs):
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            b = r.read(200)
        print("%-28s 200 %s" % (label, b[:70]))
    except Exception as e:
        print("%-28s ERR %r" % (label, e))

def q(raw):
    return "https://export.arxiv.org/api/query?" + raw

raws = [
    ("all:electron n=1", "search_query=all:electron&max_results=1"),
    ("ti-quoted n=1", "search_query=" + urllib.parse.quote('ti:"LuSh-NeRF"') + "&max_results=1"),
    ("ti-quoted n=8", "search_query=" + urllib.parse.quote('ti:"LuSh-NeRF"') + "&max_results=8"),
    ("ti-unquoted", "search_query=" + urllib.parse.quote('ti:LuSh') + "&max_results=1"),
    ("all-quoted", "search_query=" + urllib.parse.quote('all:"Neural Preset for Color Style Transfer"') + "&max_results=1"),
]
for lbl, raw in raws:
    for hn, h in [("curl-UA", {'User-Agent': 'curl/8.4.0'}), ("no-UA", {})]:
        t("%s %s" % (lbl, hn), q(raw), h)
        time.sleep(2)
