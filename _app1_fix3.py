# -*- coding: utf-8 -*-
"""04/05 第三轮：直取会议官方 proceedings / OpenReview 哈希链接，命中即存。"""
import io, os, re, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, fetch, safe_name, download  # noqa

JOB = [
    ('appendix1', 4, 'Probabilistic Salient Object Ranking', [
        'https://openreview.net/pdf/33b2a4b4fec83ce6866ce47359bf8e88f28d805a.pdf',
        'https://icml.cc/virtual/2026/poster/65130',
        'https://aiconfpaper.com/paper/icml-2026-GWeLVrNKSd',
    ]),
    ('appendix1', 5, 'Salient Object Ranking via Cyclical Perception-Viewing Interaction Modeling', [
        'https://proceedings.iclr.cc/paper_files/paper/2026/file/6d083cc1d2b3ba50982747fc394f7d6b-Paper-Conference.pdf',
        'https://proceedings.iclr.cc/paper_files/paper/2026/hash/6d083cc1d2b3ba50982747fc394f7d6b-Abstract-Conference.html',
        'https://rongjinguo.github.io/SOR_CPVIM/',
        'https://openreview.net/pdf?id=RDOlvzwSyF',
    ]),
]


def harvest(html, base):
    """从页面里抠出可能的 pdf 链接，优先含 paper_files / .pdf。"""
    out = []
    for href in re.findall(r'href="([^"]+)"', html):
        if not re.search(r'\.pdf($|\?)|paper_files|/pdf/', href, re.I):
            continue
        if href.startswith('//'):
            href = 'https:' + href
        elif href.startswith('/'):
            m = re.match(r'(https?://[^/]+)', base)
            href = m.group(1) + href
        elif not href.startswith('http'):
            continue
        out.append(href)
    seen, res = set(), []
    for u in out:
        if u not in seen:
            seen.add(u)
            res.append(u)
    return res[:10]


for grp, num, title, cands in JOB:
    fn = safe_name(grp, num, title)
    path = os.path.join(DEST, fn)
    print('\n=== %s_%02d | %s' % (grp, num, title[:70]), flush=True)
    if os.path.exists(path) and os.path.getsize(path) > 20000:
        print('    exists, skip', flush=True)
        continue
    done = False
    for u in cands:
        if done:
            break
        if u.lower().endswith('.pdf') or '/pdf/' in u:
            ok, info = download(u, path)
            print('    [direct] %s %s  <- %s' % ('OK  ' if ok else 'FAIL', info, u[:100]), flush=True)
            done = ok
            continue
        # 页面 -> 抠链接
        try:
            html = fetch(u)
        except Exception as e:
            print('    [page  ] FETCH ERR %r  <- %s' % (e, u[:90]), flush=True)
            continue
        links = harvest(html, u)
        print('    [page  ] %s -> %d candidate pdf' % (u[:80], len(links)), flush=True)
        for l in links:
            print('              %s' % l[:130], flush=True)
        for l in links:
            ok, info = download(l, path)
            print('              dl %s %s' % ('OK  ' if ok else 'FAIL', info), flush=True)
            if ok:
                done = True
                break
    print('    ==> %s' % ('GOT IT' if done else 'STILL MISSING'), flush=True)
