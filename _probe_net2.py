# -*- coding: utf-8 -*-
import json, urllib.parse, urllib.request, time
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MAIL = "kenzie.rayson@gmail.com"

def get(url, n=500):
    req = urllib.request.Request(url, headers={'User-Agent': UA + ' mailto:' + MAIL})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read(n)

# crossref polite pool
try:
    st, b = get("https://api.crossref.org/works?query.bibliographic=%s&rows=2&mailto=%s"
                % (urllib.parse.quote("Neural Preset for Color Style Transfer"), MAIL))
    d = json.loads(b.decode('utf-8', 'ignore'))
    print("crossref OK", [i.get('DOI') for i in d['message']['items']])
except Exception as e:
    print("crossref ERR", repr(e))

time.sleep(2)
# unpaywall by DOI
try:
    st, b = get("https://api.unpaywall.org/v2/10.48550/arXiv.2303.13511?email=%s" % MAIL, n=2000)
    d = json.loads(b.decode('utf-8', 'ignore'))
    print("unpaywall OK", d.get('best_oa_location', {}).get('url_for_pdf'))
except Exception as e:
    print("unpaywall ERR", repr(e))

time.sleep(2)
# openalex again, once
try:
    st, b = get("https://api.openalex.org/works?filter=doi:10.48550/arxiv.2303.13511&mailto=%s" % MAIL, n=300)
    print("openalex OK", st, b[:160])
except Exception as e:
    print("openalex ERR", repr(e))

time.sleep(2)
# semantic scholar again
try:
    st, b = get("https://api.semanticscholar.org/graph/v1/paper/search?query=Neural+Preset+for+Color+Style+Transfer&limit=1&fields=title,openAccessPdf", n=600)
    print("s2 OK", b[:300])
except Exception as e:
    print("s2 ERR", repr(e))
