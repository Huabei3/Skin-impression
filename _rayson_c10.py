# -*- coding: utf-8 -*-
"""Try to fetch the MAIN paper of C10 (not the supplemental)."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import fetch, DEST, safe_name  # noqa

CANDS = [
    'https://onlinelibrary.wiley.com/doi/pdfdirect/10.1111/cgf.14887?download=true',
    'https://onlinelibrary.wiley.com/doi/pdf/10.1111/cgf.14887',
    'https://diglib.eg.org/bitstreams/e13d7bfb-e10a-43c3-8171-d1277527e426/download',
    'https://diglib.eg.org/server/api/core/bitstreams/e13d7bfb-e10a-43c3-8171-d1277527e426/content',
]
for u in CANDS:
    try:
        data, ct = fetch(u, binary=True, tries=1)
        print('%-95s ct=%s len=%d head=%r' % (u[:95], ct, len(data), data[:8]), flush=True)
        if data[:5].startswith(b'%PDF'):
            p = os.path.join(DEST, '_c10_main_try.pdf')
            open(p, 'wb').write(data)
            print('   >>> SAVED ->', p, flush=True)
    except Exception as e:
        print('%-95s ERR %r' % (u[:95], e), flush=True)
    time.sleep(2)

print('\n--- silice.csic.es publication page ---', flush=True)
try:
    h = fetch('https://silice.csic.es/publication/508bfd5e-396e-49c4-b001-de0143098b19')
    for m in re.finditer(r'href="([^"]+)"', h):
        if re.search(r'\.pdf|doi|file|download', m.group(1), re.I):
            print('   ', m.group(1), flush=True)
except Exception as e:
    print('ERR %r' % e, flush=True)
