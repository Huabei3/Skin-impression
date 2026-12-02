# -*- coding: utf-8 -*-
import json, urllib.parse, urllib.request, time
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MAIL = "kenzie.rayson@gmail.com"

def get(url, hdrs=None, n=1500):
    h = {'User-Agent': UA}
    if hdrs:
        h.update(hdrs)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read(n)

# --- 1. arXiv API variants ---
variants = [
    ("plain-UA", "http://export.arxiv.org/api/query?search_query=all:electron&max_results=1", {'User-Agent': 'Mozilla/5.0'}),
    ("no-UA", "http://export.arxiv.org/api/query?search_query=all:electron&max_results=1", {}),
    ("curl-UA", "http://export.arxiv.org/api/query?search_query=all:electron&max_results=1", {'User-Agent': 'curl/8.4.0'}),
    ("https", "https://export.arxiv.org/api/query?search_query=all:electron&max_results=1", {'User-Agent': 'Mozilla/5.0'}),
]
for name, u, h in variants:
    try:
        st, b = get(u, h, 120)
        print("arxiv %-9s %s %s" % (name, st, b[:90]))
    except Exception as e:
        print("arxiv %-9s ERR %r" % (name, e))
    time.sleep(2)

# --- 2. Crossref ---
try:
    st, b = get("https://api.crossref.org/works?query.bibliographic=%s&rows=3&mailto=%s"
                % (urllib.parse.quote("Neural Preset for Color Style Transfer"), MAIL), n=6000)
    d = json.loads(b.decode('utf-8', 'ignore'))
    for it in d['message']['items'][:3]:
        print("CR", it.get('DOI'), '|', (it.get('title') or [''])[0][:70])
except Exception as e:
    print("crossref ERR", repr(e))

time.sleep(2)
# --- 3. Unpaywall with a real CGF DOI ---
for doi in ["10.1111/cgf.14734", "10.1145/3592429", "10.48550/arXiv.2303.13511"]:
    try:
        st, b = get("https://api.unpaywall.org/v2/%s?email=%s" % (doi, MAIL), n=3000)
        d = json.loads(b.decode('utf-8', 'ignore'))
        print("UPW", doi, '->', (d.get('best_oa_location') or {}).get('url_for_pdf'))
    except Exception as e:
        print("UPW", doi, "ERR", repr(e))
    time.sleep(2)

# --- 4. direct publisher DOI content negotiation ---
try:
    st, b = get("https://doi.org/10.1145/3592429", {'Accept': 'application/vnd.citationstyles.csl+json'}, 300)
    print("DOI-CS", st, b[:150])
except Exception as e:
    print("DOI-CS ERR", repr(e))
