# -*- coding: utf-8 -*-
"""把 _timofte_papers.json 整理成候选清单（UTF-8 安全输出）。"""
import json, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

rows = json.load(open('_timofte_papers.json', encoding='utf-8'))
print('total = %d' % len(rows))

def line(r):
    ex = r.get('externalIds') or {}
    oa = (r.get('openAccessPdf') or {}).get('url', '')
    return ('%6s | %s | %-30s | %s\n           doi=%s arx=%s\n           oa=%s'
            % (r.get('citationCount'), r.get('year'), (r.get('venue') or '')[:30],
               r.get('title'), ex.get('DOI', ''), ex.get('ArXiv', ''), oa))

print('\n########## TOP 40 by citations ##########')
for r in rows[:40]:
    print(line(r))

print('\n########## 常见 low-level 关键词命中（SR/Denoise/Deblur/Low-light/Restore）##########')
KW = ('super-resolution', 'super resolution', 'denois', 'deblur', 'restoration', 'restore',
      'low-light', 'low light', 'enhancement', 'degradation', 'inpaint', 'compression')
hit = [r for r in rows if any(k in (r.get('title') or '').lower() for k in KW)]
for r in hit[:45]:
    print('%-6s | %s | %s' % (r.get('citationCount'), r.get('year'), r.get('title')[:100]))

print('\n########## NTIRE / AIM 报告：按被引 Top 20 ##########')
ch = [r for r in rows if 'NTIRE' in (r.get('title') or '').upper()
      or (r.get('title') or '').upper().startswith('AIM')]
ch.sort(key=lambda r: -(r.get('citationCount') or 0))
for r in ch[:20]:
    print('%-6s | %s | %s' % (r.get('citationCount'), r.get('year'), r.get('title')[:100]))

print('\n########## NTIRE / AIM 报告：最新 15 篇 ##########')
ch2 = sorted(ch, key=lambda r: (-(r.get('year') or 0), -(r.get('citationCount') or 0)))
for r in ch2[:15]:
    print('%-6s | %s | %s' % (r.get('citationCount'), r.get('year'), r.get('title')[:100]))

print('\n########## 查 EDSR / WDSR / CARN / SRGAN ##########')
for kw in ['Enhanced Deep Residual', 'Wide Activation', 'Cascading Residual', 'Photo-Realistic Single Image']:
    m = [r for r in rows if kw.lower() in (r.get('title') or '').lower()]
    if m:
        for r in m[:2]:
            print(line(r))
    else:
        print('  NOT FOUND: %s' % kw)
