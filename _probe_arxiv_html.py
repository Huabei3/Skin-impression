# -*- coding: utf-8 -*-
import re, time, urllib.parse, urllib.request

BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
           "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

def get(url, n=100000):
    req = urllib.request.Request(url, headers={
        'User-Agent': BROWSER,
        'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(n).decode('utf-8', 'ignore')

for q in ["Neural Preset for Color Style Transfer",
          "LuSh-NeRF"]:
    u = ("https://arxiv.org/search/?searchtype=all&query=%s&size=50"
         % urllib.parse.quote(q))
    try:
        html = get(u)
        ids = re.findall(r'arxiv\.org/abs/([0-9]{4}\.[0-9]{4,5})', html)
        titles = re.findall(r'<p class="title is-5 mathjax">(.*?)</p>', html, re.S)
        print("Q:", q, "len", len(html), "ids", ids[:5])
        for t in titles[:3]:
            print("    ", re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', t)).strip()[:100])
    except Exception as e:
        print("ERR", q, repr(e))
    time.sleep(3)
