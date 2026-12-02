# -*- coding: utf-8 -*-
"""Probe A01 (kkbless.github.io raw links) and C10 (diglib bitstreams)."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import fetch, download, DEST, safe_name  # noqa

print('=== A01: raw HTML around title on kkbless.github.io ===', flush=True)
html = fetch('https://kkbless.github.io/')
for m in re.finditer('Color-Activating', html):
    seg = html[m.start() - 200: m.start() + 900]
    print(repr(seg), flush=True)
    break

print('\n=== C10: diglib bitstream variants ===', flush=True)
b1 = 'e13d7bfb-e10a-43c3-8171-d1277527e426'
b2 = 'c7c9209c-832a-4aa9-aa0f-d8a481998686'
cands = [
    'https://diglib.eg.org/bitstreams/%s/download' % b1,
    'https://diglib.eg.org/bitstreams/%s/download' % b2,
    'https://diglib.eg.org/server/api/core/bitstreams/%s/content' % b2,
    'https://diglib.eg.org/server/api/core/bitstreams/%s/content' % b1,
]
title = "A Hyperspectral Space of Skin Tones for Inverse Rendering of Biophysical Skin Properties"
path = os.path.join(DEST, safe_name('C', 10, title))
for u in cands:
    try:
        data, ct = fetch(u, binary=True, tries=1)
        head = data[:8]
        print('%-95s ct=%s len=%d head=%r' % (u, ct, len(data), head), flush=True)
        if head.startswith(b'%PDF'):
            open(path, 'wb').write(data)
            print('   >>> SAVED %s (%d KB)' % (path, len(data) // 1024), flush=True)
            break
        else:
            print('   body[:300]=%r' % data[:300], flush=True)
    except Exception as e:
        print('%-95s ERR %r' % (u, e), flush=True)
    time.sleep(2)
