# -*- coding: utf-8 -*-
"""Extract page-1 text of each PDF and fuzzy-compare with the expected title."""
import difflib, os, re, sys
import fitz  # pymupdf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, safe_name, norm  # noqa
from _rayson_resolve import PAPERS  # noqa

for grp, num, title in PAPERS:
    p = os.path.join(DEST, safe_name(grp, num, title))
    key = '%s%02d' % (grp, num)
    if not os.path.exists(p):
        print('%-5s MISSING' % key, flush=True)
        continue
    try:
        doc = fitz.open(p)
        txt = doc[0].get_text()
        doc.close()
    except Exception as e:
        print('%-5s UNREADABLE %r' % (key, e), flush=True)
        continue
    flat = norm(txt)[:1500]
    # best window match of the expected title inside page-1 text
    t = norm(title)
    best = 0.0
    for ln in txt.splitlines():
        n = norm(ln)
        if len(n) > 8:
            s = difflib.SequenceMatcher(None, t, n).ratio()
            best = max(best, s)
    for i in range(0, max(1, len(flat) - len(t)), 10):
        s = difflib.SequenceMatcher(None, t, flat[i:i + len(t) + 20]).ratio()
        best = max(best, s)
    pages = fitz.open(p).page_count
    flag = 'OK  ' if best >= 0.80 else ('??  ' if best >= 0.60 else 'MISMATCH')
    print('%-5s %s sim=%.2f pages=%d  %s' % (key, flag, best, pages, title[:58]), flush=True)
