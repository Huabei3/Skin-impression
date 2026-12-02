# -*- coding: utf-8 -*-
"""抓 Rynson Lau 主页 publications.html，为附录1的 8 篇找官方 PDF 直链。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import fetch, CACHE  # noqa

URL = 'https://www.cs.cityu.edu.hk/~rynson/publications.html'
fp = os.path.join(CACHE, 'rynson_pubs.html')
if os.path.exists(fp) and os.path.getsize(fp) > 5000:
    html = open(fp, encoding='utf-8', errors='ignore').read()
    print('cache hit, %d bytes' % len(html), flush=True)
else:
    html = fetch(URL)
    open(fp, 'w', encoding='utf-8').write(html)
    print('fetched, %d bytes' % len(html), flush=True)

# 页面里所有 pdf 链接，先看链接规律
pdfs = sorted(set(re.findall(r'href="([^"]*\.pdf)"', html, re.I)))
print('\n页面内 .pdf 链接总数 = %d' % len(pdfs), flush=True)
for p in pdfs[:15]:
    print('   ', p, flush=True)

KEYS = [
    ('01', 'SeqRank'),
    ('02', 'Language-Guided Salient'),
    ('03', 'Attention Shifts'),
    ('04', 'Probabilistic Salient'),
    ('05', 'Cyclical Perception'),
    ('06', 'PoseSOR'),
    ('07', 'Scanpath Prediction Using Transformers'),
    ('08', 'Revisiting Salient Object Detection'),
]
print('\n================ 逐篇定位 ================', flush=True)
found = {}
for num, key in KEYS:
    idx = html.find(key)
    print('\n--- %s | key=%r  idx=%s' % (num, key, idx), flush=True)
    if idx < 0:
        print('    NOT FOUND on homepage', flush=True)
        continue
    # 往前找最近的 <li>/<tr> 起点，往后 1200 字符窗口
    start = max(0, html.rfind('<li', 0, idx))
    if start == 0 or idx - start > 3000:
        start = max(0, idx - 1500)
    win = html[start:idx + 1500]
    txt = re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', win))
    print('    TEXT: %s' % txt[:230], flush=True)
    links = re.findall(r'href="([^"]+)"', win)
    print('    LINKS: %s' % links[:8], flush=True)
    found[num] = links
json.dump(found, open('_app_home_links.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
