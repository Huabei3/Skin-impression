# -*- coding: utf-8 -*-
"""04 最后一轮：arXiv API + PMLR(ICML2026) + 作者项目页/GitHub。"""
import io, json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, BROWSER, fetch, safe_name, download  # noqa

TITLE = 'Probabilistic Salient Object Ranking'
GRP, NUM = 'appendix1', 4
path = os.path.join(DEST, safe_name(GRP, NUM, TITLE))


def raw(url, referer=None):
    h = {'User-Agent': BROWSER, 'Accept': '*/*', 'Accept-Language': 'en-US,en;q=0.9'}
    if referer:
        h['Referer'] = referer
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
            return r.status, r.read()
    except Exception as e:
        return getattr(e, 'code', 'ERR'), repr(e).encode()


print('=== 1) arXiv API 精确标题 ===', flush=True)
q = 'http://export.arxiv.org/api/query?search_query=ti:%22Probabilistic+Salient+Object+Ranking%22&max_results=5'
st, d = raw(q)
t = d.decode('utf-8', 'ignore')
ids = re.findall(r'<id>http://arxiv\.org/abs/([^<]+)</id>', t)
tis = re.findall(r'<title>([^<]+)</title>', t)[1:]
print('  status=%s  ids=%s' % (st, ids), flush=True)
for i in tis:
    print('    title=%s' % re.sub(r'\s+', ' ', i)[:90], flush=True)
if ids:
    ok, info = download('https://arxiv.org/pdf/%s' % ids[0].split('v')[0], path)
    print('  arXiv dl %s %s' % ('OK' if ok else 'FAIL', info), flush=True)

print('\n=== 2) PMLR 卷列表找 ICML 2026 ===', flush=True)
st, d = raw('https://proceedings.mlr.press/')
t = d.decode('utf-8', 'ignore')
vols = re.findall(r'href="(v\d+)/"[^>]*>\s*([^<]{0,90})', t)
print('  found %d volumes, status=%s' % (len(vols), st), flush=True)
cand_vols = [v for v, n in vols if '2026' in n or 'ICML' in n.upper()]
for v in cand_vols[:12]:
    print('    vol %s' % v, flush=True)
for v in cand_vols[:12]:
    st2, d2 = raw('https://proceedings.mlr.press/%s/' % v)
    t2 = d2.decode('utf-8', 'ignore')
    if 'Probabilistic Salient Object Ranking' in t2:
        m = re.search(r'href="([^"]+\.pdf)"[^>]*>[^<]*Probabilistic Salient', t2)
        m2 = re.findall(r'href="([^"]+)"[^>]*>\s*<[^>]*>?\s*Probabilistic Salient Object Ranking', t2)
        print('    !! FOUND in %s -> %s %s' % (v, m.group(1) if m else '', m2[:2]), flush=True)
        for u in ([m.group(1)] if m else []) + m2[:2]:
            uu = u if u.startswith('http') else 'https://proceedings.mlr.press/%s/%s' % (v, u.lstrip('./'))
            ok, info = download(uu, path)
            print('       dl %s %s <- %s' % ('OK' if ok else 'FAIL', info, uu), flush=True)
            if ok:
                sys.exit(0)
    time.sleep(1)

print('\n=== 3) 作者项目页 / GitHub ===', flush=True)
for u in ['https://rongjinguo.github.io/ProbSOR/',
          'https://raw.githubusercontent.com/RongjinGuo/ProbSOR/main/README.md',
          'https://raw.githubusercontent.com/RongjinGuo/SOR_CPVIM/main/README.md']:
    st, d = raw(u)
    txt = d.decode('utf-8', 'ignore')
    print('  %s -> %s %d bytes' % (u[:70], st, len(txt)), flush=True)
    hits = [h for h in re.findall(r'https?://[^\s)\]"\']+', txt)
            if re.search(r'\.pdf|arxiv|openreview|proceedings', h, re.I)]
    for h in hits[:8]:
        print('      %s' % h[:120], flush=True)
    for h in hits:
        if h.lower().endswith('.pdf') or 'arxiv.org/pdf' in h:
            ok, info = download(h, path)
            print('      dl %s %s' % ('OK' if ok else 'FAIL', info), flush=True)
            if ok:
                sys.exit(0)

print('\n>>> 04 仍然缺', flush=True)
