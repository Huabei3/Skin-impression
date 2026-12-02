# -*- coding: utf-8 -*-
"""Try the other diglib bitstream + verify every downloaded PDF."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import fetch, DEST, safe_name  # noqa
from _rayson_resolve import PAPERS  # noqa

# --- which bitstream is which file name? ---
html = fetch("https://diglib.eg.org/items/9896a124-66cc-4aa5-a3fe-fc917019af85")
for m in re.finditer(r'href="(/bitstreams/[0-9a-f-]+/download)"[^>]*>([^<]{0,60})', html):
    print('BITSTREAM %s  ->  %s' % (m.group(1), m.group(2).strip()), flush=True)
for m in re.finditer(r'(v42i4_07_14887\.pdf|paper1063\.pdf)', html):
    seg = html[m.start() - 700:m.start() + 200]
    bs = re.findall(r'/bitstreams/([0-9a-f-]+)', seg)
    print('FILE %s  near-bitstreams=%s' % (m.group(1), bs[-2:]), flush=True)

b1 = 'e13d7bfb-e10a-43c3-8171-d1277527e426'
print('\n--- b1 /content ---', flush=True)
try:
    data, ct = fetch('https://diglib.eg.org/server/api/core/bitstreams/%s/content' % b1,
                     binary=True, tries=1)
    print('ct=%s len=%d head=%r' % (ct, len(data), data[:8]), flush=True)
    if data[:5].startswith(b'%PDF'):
        p = os.path.join(DEST, '_diglib_b1.pdf')
        open(p, 'wb').write(data)
        print('saved b1 ->', p, flush=True)
except Exception as e:
    print('ERR %r' % e, flush=True)

# --- verify all ---
print('\n=== VERIFY ===', flush=True)
ok = bad = miss = 0
for grp, num, title in PAPERS:
    fn = safe_name(grp, num, title)
    p = os.path.join(DEST, fn)
    if not os.path.exists(p):
        print('%-5s MISSING  %s' % ('%s%02d' % (grp, num), fn[:70]), flush=True)
        miss += 1
        continue
    sz = os.path.getsize(p)
    with open(p, 'rb') as f:
        head = f.read(8)
    tag = 'OK  ' if head.startswith(b'%PDF') else 'BAD '
    if head.startswith(b'%PDF'):
        ok += 1
    else:
        bad += 1
    print('%-5s %s %7.1f MB  %s' % ('%s%02d' % (grp, num), tag, sz / 1048576.0, fn[:64]), flush=True)
print('\nOK=%d BAD=%d MISSING=%d' % (ok, bad, miss), flush=True)
