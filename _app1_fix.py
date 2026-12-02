# -*- coding: utf-8 -*-
"""补 04 / 05 两篇：https 主页 -> arXiv -> OpenReview -> Crossref/Unpaywall"""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, fetch, norm, safe_name, arxiv_search, crossref_unpaywall, download  # noqa

TARGETS = [
    ('appendix1', 4, 'Probabilistic Salient Object Ranking',
     'http://www.cs.cityu.edu.hk/~rynson/papers/icml26b.pdf'),
    ('appendix1', 5, 'Salient Object Ranking via Cyclical Perception-Viewing Interaction Modeling',
     'http://www.cs.cityu.edu.hk/~rynson/papers/iclr26.pdf'),
]


def openreview_search(title):
    """OpenReview API v2 全文搜 -> forum id -> pdf"""
    out = []
    for base in ['https://api2.openreview.net', 'https://api.openreview.net']:
        for grp in ['ICLR.cc/2026/Conference', '']:
            url = ('%s/notes/search?term=%s&limit=20%s'
                   % (base, urllib.parse.quote(title), ('&group=' + urllib.parse.quote(grp)) if grp else ''))
            try:
                txt = fetch(url)
                d = json.loads(txt)
            except Exception as e:
                print('      OR %s ERR %r' % (base, e), flush=True)
                continue
            for n in d.get('notes', []):
                c = n.get('content', {})
                t = c.get('title')
                t = t.get('value') if isinstance(t, dict) else t
                if not t:
                    continue
                import difflib
                s = difflib.SequenceMatcher(None, norm(t), norm(title)).ratio()
                out.append({'sim': round(s, 3), 'id': n.get('id'), 'title': t, 'src': base})
            print('      OR %s group=%r -> %d hits' % (base, grp, len(d.get('notes', []))), flush=True)
            if out:
                break
        if out:
            break
    out.sort(key=lambda r: -r['sim'])
    return out[:4]


def try_dl(url, path, tag):
    ok, info = download(url, path)
    print('      [%-10s] %s %s' % (tag, 'OK  ' if ok else 'FAIL', info), flush=True)
    return ok


def main():
    for grp, num, title, home in TARGETS:
        fn = safe_name(grp, num, title)
        path = os.path.join(DEST, fn)
        print('\n=== %s_%02d | %s' % (grp, num, title), flush=True)
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            print('    exists, skip', flush=True)
            continue

        # a) https 版主页直链
        https = home.replace('http://', 'https://')
        if try_dl(https, path, 'home-https'):
            continue

        # b) arXiv 精确标题
        cands = arxiv_search(title)
        for c in cands:
            print('      arxiv sim=%.2f %s %s' % (c['sim'], c['id'], c['title'][:70]), flush=True)
        if cands and cands[0]['sim'] >= 0.90:
            if try_dl('https://arxiv.org/pdf/%s' % cands[0]['id'], path, 'arXiv'):
                continue
        time.sleep(2)

        # c) OpenReview（ICLR）
        for r in openreview_search(title):
            print('      OR sim=%.2f %s %s' % (r['sim'], r['id'], r['title'][:70]), flush=True)
            if r['sim'] >= 0.90:
                for u in ['https://openreview.net/pdf?id=%s' % r['id'],
                          'https://openreview.net/attachment?id=%s&name=pdf' % r['id']]:
                    if try_dl(u, path, 'OpenReview'):
                        break
                else:
                    continue
                break
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            continue

        # d) Crossref -> Unpaywall
        doi, urls = crossref_unpaywall(title)
        print('      doi=%s urls=%s' % (doi, urls[:3]), flush=True)
        for u in urls:
            if try_dl(u, path, 'Unpaywall'):
                break


if __name__ == '__main__':
    main()
