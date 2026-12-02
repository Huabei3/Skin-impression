# -*- coding: utf-8 -*-
"""04 诊断：403 是"文件不存在"还是"被拦"？顺便扫 GitHub 仓库和 S2。"""
import io, json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, BROWSER, safe_name, download  # noqa

TITLE = 'Probabilistic Salient Object Ranking'
path = os.path.join(DEST, safe_name('appendix1', 4, TITLE))


def head(url):
    h = {'User-Agent': BROWSER, 'Accept': '*/*',
         'Referer': 'https://www.cs.cityu.edu.hk/~rynson/publications.html'}
    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, r.headers.get('Content-Type', ''), r.read()
    except Exception as e:
        return getattr(e, 'code', 'ERR'), repr(e), b''


print('=== 1) CityU: 已知不存在文件 vs icml26 变体 ===', flush=True)
BASE = 'https://www.cs.cityu.edu.hk/~rynson/papers/'
TESTS = ['zzz_definitely_missing_9f3a.pdf', 'aaai24a.pdf',
         'icml26a.pdf', 'icml26b.pdf', 'icml26c.pdf', 'icml26.pdf',
         'ICML26b.pdf', 'icml26B.pdf', 'icml26b_supp.pdf', 'icml26b-supp.pdf']
for f in TESTS:
    st, ct, d = head(BASE + f)
    print('   %-32s -> %-4s %-22s %d bytes  pdf=%s'
          % (f, st, ct[:22], len(d), d[:5] == b'%PDF-'), flush=True)
    if st == 200 and d[:5] == b'%PDF-' and 'icml26' in f:
        open(path, 'wb').write(d)
        print('      >>> SAVED -> %s' % path, flush=True)

print('\n=== 2) GitHub 仓库文件树找 pdf ===', flush=True)
for repo in ['RongjinGuo/ProbSOR', 'RongjinGuo/SOR_CPVIM']:
    for br in ['main', 'master']:
        u = 'https://api.github.com/repos/%s/git/trees/%s?recursive=1' % (repo, br)
        st, ct, d = head(u)
        if st != 200:
            continue
        try:
            j = json.loads(d)
        except Exception:
            continue
        pdfs = [n['path'] for n in j.get('tree', []) if n['path'].lower().endswith('.pdf')]
        print('   %s@%s -> %d files, pdf=%s' % (repo, br, len(j.get('tree', [])), pdfs[:6]), flush=True)
        for p in pdfs:
            u2 = 'https://raw.githubusercontent.com/%s/%s/%s' % (repo, br, p)
            ok, info = download(u2, path)
            print('      dl %s %s <- %s' % ('OK' if ok else 'FAIL', info, p), flush=True)
            if ok:
                sys.exit(0)
        break

print('\n=== 3) 作者项目页 ===', flush=True)
for u in ['https://rongjinguo.github.io/ProbSOR/', 'https://rongjinguo.github.io/']:
    st, ct, d = head(u)
    t = d.decode('utf-8', 'ignore') if d else ''
    print('   %s -> %s %d bytes' % (u, st, len(t)), flush=True)
    for h in re.findall(r'href="([^"]+)"', t):
        if re.search(r'\.pdf', h, re.I):
            uu = h if h.startswith('http') else urllib.parse.urljoin(u, h)
            print('      pdf: %s' % uu[:120], flush=True)
            ok, info = download(uu, path)
            print('      dl %s %s' % ('OK' if ok else 'FAIL', info), flush=True)
            if ok:
                sys.exit(0)

print('\n=== 4) S2 该论文的 oa 字段 ===', flush=True)
q = 'https://api.semanticscholar.org/graph/v1/paper/search?query=%s&fields=title,year,venue,openAccessPdf,externalIds' % urllib.parse.quote(TITLE)
st, ct, d = head(q)
if st == 200:
    j = json.loads(d)
    for r in j.get('data', [])[:4]:
        print('   %s | %s | oa=%s' % (r.get('year'), r.get('title')[:70], r.get('openAccessPdf')), flush=True)
else:
    print('   S2 status=%s' % st, flush=True)

print('\n>>> 04 结论：见上方状态码', flush=True)
