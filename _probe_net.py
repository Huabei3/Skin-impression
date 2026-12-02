# -*- coding: utf-8 -*-
import json, urllib.parse, urllib.request
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

def get(url, hdrs=None, n=400):
    h = {'User-Agent': UA}
    if hdrs:
        h.update(hdrs)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read(n)

tests = [
    ("arxiv-https-api", "https://export.arxiv.org/api/query?search_query=ti:%22LuSh-NeRF%22&max_results=2"),
    ("arxiv-pdf", "https://arxiv.org/pdf/2406.14271"),
    ("openalex", "https://api.openalex.org/works?filter=title.search:LuSh-NeRF&per-page=2"),
    ("crossref", "https://api.crossref.org/works?query.bibliographic=LuSh-NeRF&rows=1"),
    ("cvf", "https://openaccess.thecvf.com/content/CVPR2023/papers/"),
]
for name, u in tests:
    try:
        st, body = get(u)
        print("%-16s %s  %s" % (name, st, body[:180].replace(b'\n', b' ')))
    except Exception as e:
        print("%-16s ERR %r" % (name, e))
