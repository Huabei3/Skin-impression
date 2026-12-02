# -*- coding: utf-8 -*-
"""Resolve PDF URLs: Crossref (title -> DOI) + Unpaywall (DOI -> OA pdf) + arXiv direct."""
import difflib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

MAIL = "kenzie.rayson@gmail.com"
UA = "rayson-paper-collector/1.0 (mailto:%s)" % MAIL
DB = '_rayson_meta.json'

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_resolve import PAPERS  # noqa: E402


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def get_json(url, tries=4, wait=5):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode('utf-8', 'ignore'))
        except Exception as e:
            last = e
            time.sleep(wait)
    raise last


def crossref(title):
    url = ("https://api.crossref.org/works?query.bibliographic=%s&rows=6&mailto=%s"
           "&select=DOI,title,container-title,issued,type"
           % (urllib.parse.quote(title), MAIL))
    d = get_json(url)
    rows = []
    for it in d['message']['items']:
        t = (it.get('title') or [''])[0]
        rows.append({
            'doi': it.get('DOI'),
            'title': t,
            'sim': round(difflib.SequenceMatcher(None, norm(t), norm(title)).ratio(), 3),
            'year': ((it.get('issued') or {}).get('date-parts') or [[None]])[0][0],
            'venue': (it.get('container-title') or [''])[0],
            'type': it.get('type'),
        })
    rows.sort(key=lambda r: -r['sim'])
    return rows[:4]


def unpaywall(doi):
    d = get_json("https://api.unpaywall.org/v2/%s?email=%s"
                 % (urllib.parse.quote(doi), MAIL))
    urls = []
    loc = d.get('best_oa_location') or {}
    for k in ('url_for_pdf', 'url'):
        if loc.get(k):
            urls.append(loc[k])
    for l in (d.get('oa_locations') or []):
        for k in ('url_for_pdf', 'url'):
            if l.get(k):
                urls.append(l[k])
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return {'is_oa': d.get('is_oa'), 'pdfs': out[:6]}


def main():
    db = {}
    if os.path.exists(DB):
        db = json.load(open(DB, encoding='utf-8'))
    for grp, num, title in PAPERS:
        key = '%s%02d' % (grp, num)
        if db.get(key, {}).get('done'):
            print('skip %s' % key, flush=True)
            continue
        rec = db.get(key, {'title': title})
        if not rec.get('cr'):
            try:
                rec['cr'] = crossref(title)
            except Exception as e:
                print('%s crossref ERR %r' % (key, e), flush=True)
                rec['cr'] = []
        best = rec['cr'][0] if rec['cr'] else None
        if best and best['sim'] >= 0.80:
            rec['best_doi'] = best['doi']
            rec['best_sim'] = best['sim']
            rec['best_title'] = best['title']
            rec['venue'] = best['venue']
            rec['year'] = best['year']
        print('=== %s | %s' % (key, title), flush=True)
        for r in rec['cr']:
            print('    cr sim=%.2f | %s | %s | %s' % (r['sim'], r['doi'], r['year'], r['title'][:70]), flush=True)
        if rec.get('best_doi'):
            doi = rec['best_doi']
            if doi.lower().startswith('10.48550/arxiv.'):
                rec['pdfs'] = ['https://arxiv.org/pdf/%s' % doi.split('.', 2)[2]]
            else:
                try:
                    up = unpaywall(doi)
                    rec['pdfs'] = up['pdfs']
                    rec['is_oa'] = up['is_oa']
                except Exception as e:
                    print('    unpaywall ERR %r' % e, flush=True)
                    rec['pdfs'] = []
            for p in rec.get('pdfs', [])[:4]:
                print('    PDF -> %s' % p, flush=True)
        rec['done'] = True
        db[key] = rec
        json.dump(db, open(DB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        time.sleep(1.2)
    print('\nDONE, saved %s' % DB, flush=True)


if __name__ == '__main__':
    main()
