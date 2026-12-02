# -*- coding: utf-8 -*-
"""附录2 素材：Radu Timofte 按被引排序的代表作（Semantic Scholar API，可复现证据）。"""
import json, sys, time, urllib.parse, urllib.request

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36'
MAIL = 'kenzie.rayson@gmail.com'


def get(url, tries=4, wait=6):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA,
                                                       'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode('utf-8', 'ignore'))
        except Exception as e:
            last = e
            time.sleep(wait)
    raise last


print('=== 1) author search ===', flush=True)
d = get('https://api.semanticscholar.org/graph/v1/author/search?query=%s&fields=name,affiliations,paperCount,citationCount,hIndex'
        % urllib.parse.quote('Radu Timofte'))
for a in d.get('data', [])[:6]:
    print('  %-22s | papers=%-5s cites=%-8s h=%-4s | %s'
          % (a['name'], a.get('paperCount'), a.get('citationCount'), a.get('hIndex'),
             (a.get('affiliations') or [''])[:2]), flush=True)

aid = d['data'][0]['authorId']
print('\nchosen authorId = %s (%s)\n' % (aid, d['data'][0]['name']), flush=True)

print('=== 2) top papers by citationCount ===', flush=True)
p = get('https://api.semanticscholar.org/graph/v1/author/%s/papers'
        '?fields=title,year,citationCount,venue,externalIds,openAccessPdf&limit=500' % aid)
rows = sorted(p['data'], key=lambda r: -(r.get('citationCount') or 0))
json.dump(rows, open('_timofte_papers.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('\n--- 全部论文里 Top 30（按被引） ---', flush=True)
for r in rows[:30]:
    doi = (r.get('externalIds') or {}).get('DOI', '')
    arx = (r.get('externalIds') or {}).get('ArXiv', '')
    oa = (r.get('openAccessPdf') or {}).get('url', '')
    print('%6s | %s | %-34s | %s' % (r.get('citationCount'), r.get('year'),
                                     (r.get('venue') or '')[:34], r.get('title')[:78]), flush=True)
    print('         doi=%s arx=%s oa=%s' % (doi, arx, oa[:90]), flush=True)

print('\n--- 只看 NTIRE / AIM challenge 报告（按年倒序） ---', flush=True)
ch = [r for r in rows if 'NTIRE' in (r.get('title') or '').upper()
      or 'AIM ' in (r.get('title') or '').upper()
      or (r.get('title') or '').upper().startswith('AIM')]
ch.sort(key=lambda r: (-(r.get('year') or 0), -(r.get('citationCount') or 0)))
for r in ch[:40]:
    print('%s | cites=%-5s | %s' % (r.get('year'), r.get('citationCount'), r.get('title')[:95]), flush=True)
print('\ntotal NTIRE/AIM = %d' % len(ch), flush=True)
print('\ntotal papers returned = %d' % len(rows), flush=True)
