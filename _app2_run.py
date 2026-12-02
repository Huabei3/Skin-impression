# -*- coding: utf-8 -*-
"""附录2（Radu Timofte 线）：按被引证据选 8 篇 -> 解析 -> 下载 -> 校验。
命名: <DEST>/appendix2_%02d_{full title}.pdf
依据: _timofte_papers.json（Semantic Scholar, authorId 1732855, 608 篇）
"""
import difflib, io, json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import (DEST, BROWSER, fetch, norm, safe_name, arxiv_search,
                            crossref_unpaywall, download)  # noqa

APP2 = [
    (1, 'SwinIR: Image Restoration Using Swin Transformer'),
    (2, 'Designing a Practical Degradation Model for Deep Blind Image Super-Resolution'),
    (3, 'Plug-and-Play Image Restoration With Deep Denoiser Prior'),
    (4, 'Deep Unfolding Network for Image Super-Resolution'),
    (5, 'Retinexformer: One-stage Retinex-based Transformer for Low-light Image Enhancement'),
    (6, 'RePaint: Inpainting using Denoising Diffusion Probabilistic Models'),
    (7, 'The Fourth Challenge on Image Super-Resolution (\u2a09 4) at NTIRE 2026: Benchmark Results and Method Overview'),
    (8, 'The Second Challenge on Real-World Face Restoration at NTIRE 2026: Methods and Results'),
]

DB = json.load(open('_timofte_papers.json', encoding='utf-8'))


def look(title):
    """在 S2 数据里按标题相似度找最匹配记录。"""
    best, bs = None, -1
    for r in DB:
        s = difflib.SequenceMatcher(None, norm(r.get('title')), norm(title)).ratio()
        if s > bs:
            bs, best = s, r
    return best, round(bs, 3)


def fetch_arxiv_api(title):
    q = ('http://export.arxiv.org/api/query?search_query=ti:%22%s%22&max_results=3'
         % urllib.parse.quote(title))
    try:
        req = urllib.request.Request(q, headers={'User-Agent': BROWSER})
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read().decode('utf-8', 'ignore')
    except Exception as e:
        print('      arxiv-api ERR %r' % e, flush=True)
        return []
    return re.findall(r'<id>http://arxiv\.org/abs/([^<]+)</id>', t)


def main():
    os.makedirs(DEST, exist_ok=True)
    report = []
    for num, title in APP2:
        fn = safe_name('appendix2', num, title)
        path = os.path.join(DEST, fn)
        print('\n=== appendix2_%02d | %s' % (num, title[:78]), flush=True)
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            print('    exists, skip', flush=True)
            report.append((num, title, 'exists', ''))
            continue

        rec, sim = look(title)
        print('    S2 match sim=%.3f | %s | cites=%s | %s'
              % (sim, rec.get('year'), rec.get('citationCount'), rec.get('title', '')[:70]), flush=True)
        ex = rec.get('externalIds') or {}
        cands = []
        if ex.get('ArXiv'):
            cands.append(('https://arxiv.org/pdf/%s' % ex['ArXiv'], 'S2-arXiv:%s' % ex['ArXiv']))
        oa = (rec.get('openAccessPdf') or {}).get('url')
        if oa:
            cands.append((oa, 'S2-oa'))

        ok = False
        src = ''
        for u, tag in cands:
            ok, info = download(u, path)
            print('    [%s] %s %s' % (tag, 'OK  ' if ok else 'FAIL', info), flush=True)
            if ok:
                src = tag
                break

        if not ok:
            for aid in fetch_arxiv_api(re.sub(r'[\u2a09\u00d7x]\s*4', '4', title))[:2]:
                ok, info = download('https://arxiv.org/pdf/%s' % aid.split('v')[0], path)
                print('    [arxiv-api %s] %s %s' % (aid, 'OK  ' if ok else 'FAIL', info), flush=True)
                if ok:
                    src = 'arxiv-api:%s' % aid
                    break
            time.sleep(2)

        if not ok:
            c = arxiv_search(title)
            for x in c:
                print('      arxiv-search sim=%.2f %s %s' % (x['sim'], x['id'], x['title'][:65]), flush=True)
            if c and c[0]['sim'] >= 0.92:
                ok, info = download('https://arxiv.org/pdf/%s' % c[0]['id'], path)
                print('    [arxiv-search] %s %s' % ('OK  ' if ok else 'FAIL', info), flush=True)
                if ok:
                    src = 'arxiv-search:%s' % c[0]['id']
            time.sleep(2)

        if not ok:
            doi, urls = crossref_unpaywall(title)
            print('    crossref doi=%s urls=%s' % (doi, urls[:2]), flush=True)
            for u in urls:
                ok, info = download(u, path)
                print('    [unpaywall] %s %s' % ('OK  ' if ok else 'FAIL', info), flush=True)
                if ok:
                    src = 'unpaywall:%s' % doi
                    break

        report.append((num, title, ('OK %s' % info) if ok else ('FAIL %s' % info), src))

    print('\n================ 附录2 报告 ================', flush=True)
    for num, title, st, src in report:
        print('%02d | %-16s | %-22s | %s' % (num, st, src[:22], title[:62]), flush=True)


if __name__ == '__main__':
    main()
