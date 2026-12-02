# -*- coding: utf-8 -*-
import json, time, urllib.parse, urllib.request

BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
           "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

def get(url, hdrs=None, n=400):
    h = {'User-Agent': BROWSER,
         'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
         'Accept-Language': 'en-US,en;q=0.9'}
    if hdrs:
        h.update(hdrs)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.headers.get('Content-Type'), r.read(n)

for lbl, u in [
    ("CVF-2023-index", "https://openaccess.thecvf.com/CVPR2023"),
    ("CVF-2023-all", "https://openaccess.thecvf.com/CVPR2023?day=all"),
    ("CVF-paper-html", "https://openaccess.thecvf.com/content/CVPR2023/html/Zhang_Neural_Preset_for_Color_Style_Transfer_CVPR_2023_paper.html"),
    ("CVF-pdf", "https://openaccess.thecvf.com/content/CVPR2023/papers/Zhang_Neural_Preset_for_Color_Style_Transfer_CVPR_2023_paper.pdf"),
]:
    try:
        st, ct, b = get(u)
        print("%-18s %s %s %s" % (lbl, st, ct, b[:110].replace(b'\n', b' ')))
    except Exception as e:
        print("%-18s ERR %r" % (lbl, e))
    time.sleep(2)

# semantic scholar retry
for q in ["Neural Preset for Color Style Transfer",
          "Personalized Preference Fine-tuning of Diffusion Models"]:
    u = ("https://api.semanticscholar.org/graph/v1/paper/search/match?query=%s"
         "&fields=title,year,venue,openAccessPdf,externalIds"
         % urllib.parse.quote(q))
    try:
        st, ct, b = get(u, {'Accept': 'application/json'}, 900)
        print("S2 %-40s %s %s" % (q[:40], st, b[:400]))
    except Exception as e:
        print("S2 %-40s ERR %r" % (q[:40], e))
    time.sleep(5)
