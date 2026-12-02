# -*- coding: utf-8 -*-
"""04 终局：aiconfpaper 镜像 / OpenReview 换 UA / scholar.archive.org / PMLR 卷扫描"""
import io, os, re, sys, time, urllib.parse, urllib.request
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, BROWSER, safe_name, download  # noqa

TITLE = 'Probabilistic Salient Object Ranking'
path = os.path.join(DEST, safe_name('appendix1', 4, TITLE))


def raw(url, ua=None, referer=None, w=60):
    h = {'User-Agent': ua or BROWSER, 'Accept': '*/*'}
    if referer:
        h['Referer'] = referer
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=w) as r:
            return r.status, r.read().decode('utf-8', 'ignore')
    except Exception as e:
        return getattr(e, 'code', 'ERR'), repr(e)


def harvest(t, base):
    out = []
    for h in re.findall(r'href="([^"]+)"', t):
        if re.search(r'\.pdf($|\?)|/pdf/|paper_files', h, re.I):
            if h.startswith('//'):
                h = 'https:' + h
            elif h.startswith('/'):
                m = re.match(r'(https?://[^/]+)', base)
                h = m.group(1) + h
            elif not h.startswith('http'):
                continue
            out.append(h)
    seen, res = set(), []
    for u in out:
        if u not in seen:
            seen.add(u)
            res.append(u)
    return res[:8]


print('=== 1) aiconfpaper 镜像 ===', flush=True)
for u in ['https://aiconfpaper.com/paper/icml-2026-GWeLVrNKSd']:
    st, t = raw(u, referer='https://www.google.com/')
    print('   %s -> %s len=%d' % (u, st, len(t) if isinstance(t, str) else 0), flush=True)
    if isinstance(t, str) and st == 200:
        ls = harvest(t, u)
        print('      pdf links=%s' % ls, flush=True)
        for l in ls:
            ok, info = download(l, path)
            print('      dl %s %s' % ('OK' if ok else 'FAIL', info), flush=True)
            if ok:
                sys.exit(0)

print('\n=== 2) OpenReview 换 UA 试 ===', flush=True)
for ua in ['curl/8.8.0', 'Wget/1.21.4', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15', 'python-requests/2.31.0']:
    for u in ['https://openreview.net/pdf/33b2a4b4fec83ce6866ce47359bf8e88f28d805a.pdf',
              'https://openreview.net/pdf?id=GWeLVrNKSd']:
        st, t = raw(u, ua=ua, referer='https://openreview.net/forum?id=GWeLVrNKSd')
        ok = isinstance(t, str) and False
        print('   ua=%-28s %s -> %s' % (ua[:28], u[-40:], st), flush=True)
    time.sleep(1)

print('\n=== 3) scholar.archive.org ===', flush=True)
st, t = raw('https://scholar.archive.org/search?q=%s' % urllib.parse.quote('"%s"' % TITLE))
print('   status=%s len=%d' % (st, len(t) if isinstance(t, str) else 0), flush=True)
if isinstance(t, str) and st == 200:
    for m in re.finditer(r'href="(/[^"]*?\.pdf|https?://[^"]*?\.pdf)"', t):
        print('      %s' % m.group(1)[:140], flush=True)

print('\n=== 4) PMLR 扫卷找 ICML 2026 ===', flush=True)
st, t = raw('https://proceedings.mlr.press/')
vols = sorted(set(re.findall(r'href="(v\d+)[/"]', t)), key=lambda v: -int(v[1:]))
print('   newest volumes: %s' % vols[:10], flush=True)
for v in vols[:14]:
    st2, t2 = raw('https://proceedings.mlr.press/%s/' % v, w=45)
    if not isinstance(t2, str):
        continue
    name = ''
    m = re.search(r'<h1[^>]*>(.{0,120}?)</h1>', t2, re.S)
    if m:
        name = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', m.group(1))).strip()
    print('   %s | %s' % (v, name[:95]), flush=True)
    if 'Probabilistic Salient Object Ranking' in t2:
        print('      !!! FOUND in %s' % v, flush=True)
        for l in harvest(t2, 'https://proceedings.mlr.press/%s/' % v):
            if 'Prob' in l or True:
                pass
        # 精确定位该标题所在的条目
        i = t2.find('Probabilistic Salient Object Ranking')
        win = t2[max(0, i - 3000):i + 300]
        for l in harvest(win, 'https://proceedings.mlr.press/%s/' % v):
            ok, info = download(l, path)
            print('      dl %s %s <- %s' % ('OK' if ok else 'FAIL', info, l[-50:]), flush=True)
            if ok:
                sys.exit(0)
    time.sleep(1)
print('\n>>> 04 最终仍未拿到', flush=True)
