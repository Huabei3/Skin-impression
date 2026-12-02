# -*- coding: utf-8 -*-
"""04 收尾：读 ProbSOR README 找论文链接 + mlanthology + PMLR 结构 + arXiv API 正确编码。"""
import io, os, re, sys, time, urllib.parse, urllib.request, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, BROWSER, safe_name, download  # noqa

TITLE = 'Probabilistic Salient Object Ranking'
path = os.path.join(DEST, safe_name('appendix1', 4, TITLE))


def raw(url, referer=None):
    h = {'User-Agent': BROWSER, 'Accept': 'text/html,application/xhtml+xml,*/*',
         'Accept-Language': 'en-US,en;q=0.9'}
    if referer:
        h['Referer'] = referer
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
            return r.status, r.read().decode('utf-8', 'ignore')
    except Exception as e:
        return getattr(e, 'code', 'ERR'), repr(e)


print('=== 1) ProbSOR README 全文 ===', flush=True)
st, t = raw('https://raw.githubusercontent.com/RongjinGuo/ProbSOR/main/README.md')
for line in t.splitlines():
    if line.strip():
        print('   | %s' % line[:170], flush=True)

print('\n=== 2) arXiv API（严格编码）===', flush=True)
q = 'http://export.arxiv.org/api/query?' + urllib.parse.urlencode(
    {'search_query': 'ti:"%s"' % TITLE, 'max_results': '5'})
print('   query=%s' % q, flush=True)
st, t = raw(q)
print('   status=%s len=%d' % (st, len(t)), flush=True)
print('   ids=%s' % re.findall(r'<id>http://arxiv\.org/abs/([^<]+)</id>', t), flush=True)

print('\n=== 3) mlanthology ICML 2026 ===', flush=True)
for u in ['https://mlanthology.org/icml/2026/',
          'https://mlanthology.org/search/?q=Probabilistic+Salient+Object+Ranking']:
    st, t = raw(u)
    print('   %s -> %s len=%d' % (u[:70], st, len(t)), flush=True)
    if isinstance(t, str) and st == 200:
        hits = [h for h in re.findall(r'href="([^"]+)"', t) if 'prob' in h.lower() or 'salient' in h.lower()]
        print('      hits=%s' % hits[:6], flush=True)

print('\n=== 4) PMLR 首页锚点结构 ===', flush=True)
st, t = raw('https://proceedings.mlr.press/')
print('   status=%s len=%d' % (st, len(t)), flush=True)
anchors = re.findall(r'<a\s+href="([^"]+)"[^>]*>(.{0,70}?)</a>', t, re.S)
print('   total anchors=%d' % len(anchors), flush=True)
for h, txt in anchors[:25]:
    print('      %-26s | %s' % (h[:26], re.sub(r'\s+', ' ', txt)[:60]), flush=True)
icml = [(h, txt) for h, txt in anchors if 'ICML' in txt.upper() or 'International Conference on Machine Learning' in txt]
print('   ICML-ish: %s' % [(h, re.sub(r'\s+', ' ', x)[:50]) for h, x in icml[:8]], flush=True)
