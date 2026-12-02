# -*- coding: utf-8 -*-
"""04/05 第二轮：带 Referer 直取 + OpenReview API + PMLR"""
import io, json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, BROWSER, fetch, safe_name, download  # noqa

REF = 'https://www.cs.cityu.edu.hk/~rynson/publications.html'


def raw(url, referer=None, method='GET'):
    h = {'User-Agent': BROWSER, 'Accept': '*/*', 'Accept-Language': 'en-US,en;q=0.9'}
    if referer:
        h['Referer'] = referer
    req = urllib.request.Request(url, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = r.read()
            return r.status, r.headers.get('Content-Type', ''), d
    except Exception as e:
        return getattr(e, 'code', 'ERR'), repr(e), b''


print('===== A) 主页 papers/ 目录 与 带 Referer 直取 =====', flush=True)
for u in ['https://www.cs.cityu.edu.hk/~rynson/papers/',
          'https://www.cs.cityu.edu.hk/~rynson/papers/icml26b.pdf',
          'https://www.cs.cityu.edu.hk/~rynson/papers/iclr26.pdf']:
    st, ct, d = raw(u, referer=REF)
    print('  %-62s -> %s %s %d bytes' % (u[-62:], st, ct[:30], len(d)), flush=True)
    if u.endswith('/') and d:
        names = re.findall(r'href="([^"]+)"', d.decode('utf-8', 'ignore'))
        print('      entries=%d' % len(names), flush=True)
        print('      %s' % names[:40], flush=True)

print('\n===== B) OpenReview API 取 pdf 字段 =====', flush=True)
for nid in ['RDOlvzwSyF']:
    for base in ['https://api2.openreview.net', 'https://api.openreview.net']:
        st, ct, d = raw('%s/notes?id=%s' % (base, nid))
        print('  %s -> %s %d bytes' % (base, st, len(d)), flush=True)
        if d:
            try:
                j = json.loads(d)
                for n in j.get('notes', []):
                    c = n.get('content', {})
                    out = {}
                    for k, v in c.items():
                        out[k] = v.get('value') if isinstance(v, dict) else v
                    print('      keys=%s' % list(out.keys()), flush=True)
                    for k in ('pdf', 'title', 'venue', 'html'):
                        if k in out:
                            print('      %s = %s' % (k, str(out[k])[:140]), flush=True)
            except Exception as e:
                print('      json ERR %r' % e, flush=True)

print('\n===== C) 带 Referer 的 OpenReview pdf =====', flush=True)
for u in ['https://openreview.net/pdf?id=RDOlvzwSyF',
          'https://openreview.net/attachment?id=RDOlvzwSyF&name=pdf']:
    st, ct, d = raw(u, referer='https://openreview.net/forum?id=RDOlvzwSyF')
    print('  %-58s -> %s %s %d bytes  pdf=%s'
          % (u[-58:], st, ct[:25], len(d), d[:5].startswith(b'%PDF')), flush=True)

print('\n===== D) PMLR 找 ICML 2026 =====', flush=True)
st, ct, d = raw('https://proceedings.mlr.press/')
print('  mlr.press -> %s %d bytes' % (st, len(d)), flush=True)
if d:
    txt = d.decode('utf-8', 'ignore')
    for m in re.finditer(r'href="(v\d+[^"]*)"[^>]*>([^<]{0,60})', txt):
        if '2026' in m.group(2) or 'ICML' in m.group(2):
            print('      %s | %s' % (m.group(1), m.group(2).strip()), flush=True)
