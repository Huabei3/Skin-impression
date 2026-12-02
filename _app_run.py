# -*- coding: utf-8 -*-
"""附录1（8 篇显著性排序）解析 + 下载 + 首页标题校验。
命名: <DEST>/appendix1_%02d_{full title}.pdf
"""
import difflib, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import (DEST, CACHE, BROWSER, fetch, norm, safe_name,
                             arxiv_search, crossref_unpaywall, load_cvf_index_cached,
                             download)  # noqa
import urllib.request

# (grp, num, full title, 主页定位 key)
APP1 = [
    ('appendix1', 1, 'SeqRank: Sequential Ranking of Salient Objects', 'SeqRank'),
    ('appendix1', 2, 'Language-Guided Salient Object Ranking', 'Language-Guided Salient Object Ranking'),
    ('appendix1', 3, 'Inferring Attention Shifts for Salient Instance Ranking', 'Inferring Attention Shifts'),
    ('appendix1', 4, 'Probabilistic Salient Object Ranking', 'Probabilistic Salient Object Ranking'),
    ('appendix1', 5, 'Salient Object Ranking via Cyclical Perception-Viewing Interaction Modeling', 'Cyclical Perception-Viewing'),
    ('appendix1', 6, 'PoseSOR: Human Pose Can Guide Our Attention', 'PoseSOR'),
    ('appendix1', 7, 'Unifying Top-down and Bottom-up Scanpath Prediction Using Transformers', None),
    ('appendix1', 8, 'Revisiting Salient Object Detection: Simultaneous Detection, Ranking, and Subitizing of Multiple Salient Objects', None),
]

HOME = 'https://www.cs.cityu.edu.hk/~rynson/publications.html'
HP = os.path.join(CACHE, 'rynson_pubs.html')


def home_links():
    """标题之后第一个锚文本为 paper 的链接 = 该论文官方 PDF。"""
    html = open(HP, encoding='utf-8', errors='ignore').read()
    out = {}
    for _g, _n, title, key in APP1:
        if not key:
            continue
        i = html.find(key)
        if i < 0:
            print('  [home] %-30s NOT FOUND' % key, flush=True)
            continue
        win = html[i:i + 2000]
        hit = None
        for href, txt in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', win, re.S):
            t = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', txt)).strip().lower()
            if t == 'paper' and href.lower().endswith('.pdf'):
                hit = href
                break
        out[key] = hit
        print('  [home] %-30s -> %s' % (key, hit), flush=True)
    return out


def cvf_index_with_2018():
    idx = dict(load_cvf_index_cached())
    fp = os.path.join(CACHE, 'CVPR2018.html')
    if os.path.exists(fp) and os.path.getsize(fp) > 10000:
        html = open(fp, encoding='utf-8', errors='ignore').read()
    else:
        print('  fetching CVF CVPR2018 ...', flush=True)
        html = fetch('https://openaccess.thecvf.com/CVPR2018?day=all')
        open(fp, 'w', encoding='utf-8').write(html)
    pat = re.compile(r'<dt class="ptitle">.*?<a href="([^"]+)">(.*?)</a>.*?<a href="([^"]+\.pdf)">', re.S)
    n = 0
    for _l, title, pdf in pat.findall(html):
        t = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', title)).strip()
        idx[norm(t)] = 'https://openaccess.thecvf.com/' + pdf.lstrip('/')
        n += 1
    print('  CVF2018 indexed %d' % n, flush=True)
    return idx


def main():
    os.makedirs(DEST, exist_ok=True)
    hl = home_links()
    cvf = cvf_index_with_2018()
    urls = {}
    report = []

    for grp, num, title, key in APP1:
        fn = safe_name(grp, num, title)
        path = os.path.join(DEST, fn)
        print('\n=== %s_%02d | %s' % (grp, num, title[:75]), flush=True)
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            print('    exists, skip', flush=True)
            report.append((num, title, 'exists', fn, ''))
            continue

        rec = {}
        if key and hl.get(key):
            rec = {'url': hl[key], 'src': 'homepage'}
        if not rec and norm(title) in cvf:
            rec = {'url': cvf[norm(title)], 'src': 'CVF'}
        if not rec:
            cands = arxiv_search(title)
            for c in cands:
                print('    arxiv sim=%.2f %s %s' % (c['sim'], c['id'], c['title'][:65]), flush=True)
            if cands and cands[0]['sim'] >= 0.90:
                rec = {'url': 'https://arxiv.org/pdf/%s' % cands[0]['id'],
                       'src': 'arXiv:%s(%.2f)' % (cands[0]['id'], cands[0]['sim'])}
            time.sleep(2)
        if not rec:
            doi, cand = crossref_unpaywall(title)
            if cand:
                rec = {'url': cand[0], 'alt': cand[1:], 'src': 'Unpaywall:%s' % doi}

        if not rec.get('url'):
            print('    !! UNRESOLVED', flush=True)
            report.append((num, title, 'UNRESOLVED', fn, ''))
            urls[title] = rec
            continue

        print('    src=%s  url=%s' % (rec['src'], rec['url']), flush=True)
        ok, info = download(rec['url'], path)
        if not ok:
            for alt in rec.get('alt', []):
                ok, info = download(alt, path)
                if ok:
                    rec['url'] = alt
                    break
        print('    %s %s' % ('OK  ' if ok else 'FAIL', info), flush=True)
        report.append((num, title, ('OK %s' % info) if ok else ('FAIL %s' % info), fn, rec.get('src', '')))
        urls[title] = rec
        time.sleep(1)

    json.dump(urls, open('_app1_urls.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n================ 附录1 报告 ================', flush=True)
    for num, title, st, fn, src in report:
        print('%02d | %-16s | %-28s | %s' % (num, st, src[:28], title[:60]), flush=True)


if __name__ == '__main__':
    main()
