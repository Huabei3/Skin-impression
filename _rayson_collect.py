# -*- coding: utf-8 -*-
"""Collect PDFs for the 37 papers in 调研_三方向论文阅读清单.md.

Sources (in order):
  1. CVF Open Access index pages (CVPR/ICCV/ECCV)   -> exact paper pdf
  2. arXiv website search (HTML)                    -> arxiv.org/pdf/<id>
  3. Crossref DOI + Unpaywall                       -> publisher OA pdf

Output: <DEST>/{A|B|C}_{nn}_{full title}.pdf
"""
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
           "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
MAIL = "kenzie.rayson@gmail.com"
DEST = r"D:\work\secondYearMaster\apply\cold email\emailed\Rayson Lau\papers"
CACHE = '_rayson_cache'
URLS_DB = '_rayson_urls.json'

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_resolve import PAPERS  # noqa: E402

CVF_PAGES = [
    ("CVPR2022", "https://openaccess.thecvf.com/CVPR2022?day=all"),
    ("CVPR2023", "https://openaccess.thecvf.com/CVPR2023?day=all"),
    ("CVPR2024", "https://openaccess.thecvf.com/CVPR2024?day=all"),
    ("CVPR2025", "https://openaccess.thecvf.com/CVPR2025?day=all"),
    ("ICCV2023", "https://openaccess.thecvf.com/ICCV2023?day=all"),
    ("ICCV2025", "https://openaccess.thecvf.com/ICCV2025?day=all"),
    ("ECCV2024", "https://openaccess.thecvf.com/ECCV2024?day=all"),
]


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def fetch(url, binary=False, tries=3, wait=6, referer=None):
    last = None
    for _ in range(tries):
        try:
            h = {'User-Agent': BROWSER,
                 'Accept': '*/*',
                 'Accept-Language': 'en-US,en;q=0.9'}
            if referer:
                h['Referer'] = referer
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read()
                return (data, r.headers.get('Content-Type', '')) if binary \
                    else data.decode('utf-8', 'ignore')
        except Exception as e:
            last = e
            time.sleep(wait)
    raise last


def load_cvf_index():
    os.makedirs(CACHE, exist_ok=True)
    index = {}
    for name, url in CVF_PAGES:
        fp = os.path.join(CACHE, '%s.html' % name)
        if os.path.exists(fp) and os.path.getsize(fp) > 10000:
            html = open(fp, encoding='utf-8', errors='ignore').read()
        else:
            try:
                print('  fetching CVF %s ...' % name, flush=True)
                html = fetch(url)
                open(fp, 'w', encoding='utf-8').write(html)
                time.sleep(3)
            except Exception as e:
                print('  CVF %s ERR %r' % (name, e), flush=True)
                continue
        pat = re.compile(r'<dt class="ptitle">.*?<a href="([^"]+)">(.*?)</a>.*?'
                         r'<a href="([^"]+\.pdf)">', re.S)
        cnt = 0
        for _html_link, title, pdf in pat.findall(html):
            t = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', title)).strip()
            index[norm(t)] = 'https://openaccess.thecvf.com/' + pdf.lstrip('/')
            cnt += 1
        print('  CVF %s: %d papers indexed' % (name, cnt), flush=True)
    json.dump(index, open(os.path.join(CACHE, 'cvf_index.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    return index


def load_cvf_index_cached():
    fp = os.path.join(CACHE, 'cvf_index.json')
    if os.path.exists(fp):
        return json.load(open(fp, encoding='utf-8'))
    return {}


def arxiv_search(title):
    url = ("https://arxiv.org/search/?searchtype=all&query=%s&size=50"
           % urllib.parse.quote(title))
    try:
        html = fetch(url)
    except Exception as e:
        print('    arxiv search ERR %r' % e, flush=True)
        return []
    out = []
    for blk in re.split(r'<li class="arxiv-result">', html)[1:]:
        m_id = re.search(r'arxiv\.org/abs/([0-9]{4}\.[0-9]{4,5})', blk)
        m_ti = re.search(r'<p class="title is-5 mathjax">(.*?)</p>', blk, re.S)
        if m_id and m_ti:
            t = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', m_ti.group(1))).strip()
            out.append({'id': m_id.group(1), 'title': t,
                        'sim': round(difflib.SequenceMatcher(None, norm(t), norm(title)).ratio(), 3)})
    out.sort(key=lambda r: -r['sim'])
    return out[:3]


def crossref_unpaywall(title):
    try:
        d = json.loads(fetch(
            "https://api.crossref.org/works?query.bibliographic=%s&rows=5&mailto=%s"
            "&select=DOI,title,container-title,issued"
            % (urllib.parse.quote(title), MAIL)))
    except Exception as e:
        print('    crossref ERR %r' % e, flush=True)
        return None, []
    best, bs = None, -1
    for it in d['message']['items']:
        t = (it.get('title') or [''])[0]
        s = difflib.SequenceMatcher(None, norm(t), norm(title)).ratio()
        if s > bs:
            bs, best = s, it
    if not best or bs < 0.80:
        return None, []
    doi = best['DOI']
    if doi.lower().startswith('10.48550/arxiv.'):
        return doi, ['https://arxiv.org/pdf/%s' % doi.split('.', 2)[2]]
    try:
        up = json.loads(fetch("https://api.unpaywall.org/v2/%s?email=%s"
                              % (urllib.parse.quote(doi), MAIL)))
    except Exception as e:
        print('    unpaywall ERR %r' % e, flush=True)
        return doi, []
    urls = []
    for loc in ([up.get('best_oa_location')] + (up.get('oa_locations') or [])):
        if not loc:
            continue
        for k in ('url_for_pdf', 'url'):
            if loc.get(k):
                urls.append(loc[k])
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return doi, out[:5]


def safe_name(grp, num, title):
    t = title
    for ch in '\\/:*?"<>|':
        t = t.replace(ch, '-')
    t = re.sub(r'\s+', ' ', t).strip()
    return '%s_%02d_%s.pdf' % (grp, num, t)


def download(url, path, referer=None):
    try:
        data, ct = fetch(url, binary=True, referer=referer)
    except urllib.error.HTTPError as e:
        return False, 'HTTP %s' % e.code
    except Exception as e:
        return False, repr(e)
    if not data[:5].startswith(b'%PDF'):
        return False, 'not-pdf (%s, %d bytes)' % (ct, len(data))
    with open(path, 'wb') as f:
        f.write(data)
    return True, '%d KB' % (len(data) // 1024)


def main():
    os.makedirs(DEST, exist_ok=True)
    meta = json.load(open(URLS_DB, encoding='utf-8')) if os.path.exists(URLS_DB) else {}
    cvf = load_cvf_index_cached()
    if not cvf:
        cvf = load_cvf_index()

    report = []
    for grp, num, title in PAPERS:
        key = '%s%02d' % (grp, num)
        fn = safe_name(grp, num, title)
        path = os.path.join(DEST, fn)
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            print('%s  exists, skip' % key, flush=True)
            report.append((key, title, 'exists', fn))
            continue
        rec = meta.get(key, {})
        print('=== %s | %s' % (key, title), flush=True)

        # 1. CVF exact
        if not rec.get('url') and norm(title) in cvf:
            rec['url'] = cvf[norm(title)]
            rec['src'] = 'CVF'

        # 2. arXiv website search
        if not rec.get('url'):
            cands = arxiv_search(title)
            for c in cands:
                print('    arxiv sim=%.2f %s %s' % (c['sim'], c['id'], c['title'][:70]), flush=True)
            if cands and cands[0]['sim'] >= 0.90:
                rec['url'] = 'https://arxiv.org/pdf/%s' % cands[0]['id']
                rec['src'] = 'arXiv:%s sim=%.2f' % (cands[0]['id'], cands[0]['sim'])
            time.sleep(2)

        # 3. Crossref -> Unpaywall
        if not rec.get('url'):
            doi, urls = crossref_unpaywall(title)
            if urls:
                rec['url'] = urls[0]
                rec['src'] = 'Unpaywall:%s' % doi
                rec['alt'] = urls[1:]
            else:
                rec['doi'] = doi
            time.sleep(1)

        meta[key] = rec
        json.dump(meta, open(URLS_DB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

        if not rec.get('url'):
            print('    !! UNRESOLVED', flush=True)
            report.append((key, title, 'UNRESOLVED', fn))
            continue

        ok, info = download(rec['url'], path, referer=rec['url'])
        print('    %s %s  <- %s' % ('OK ' if ok else 'FAIL', info, rec['url']), flush=True)
        if not ok and rec.get('alt'):
            for alt in rec['alt']:
                ok, info = download(alt, path)
                print('    retry %s %s' % ('OK' if ok else 'FAIL', alt), flush=True)
                if ok:
                    break
        report.append((key, title, ('OK %s' % info) if ok else ('FAIL %s' % info), fn))

    print('\n================ REPORT ================', flush=True)
    for key, title, st, fn in report:
        print('%-5s %-14s %s' % (key, st, title[:80]), flush=True)
    json.dump(report, open('_rayson_report.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
