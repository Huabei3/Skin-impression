# -*- coding: utf-8 -*-
"""arXiv exact-title lookup for the missing papers + inspect homepage links."""
import re
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

TITLES = [
    "3D Face Recognition: A Comprehensive Survey in 2022",
    "3D Face Recognition on Low-Quality Data via Dual Contrastive Learning",
    "3D Face Recognition with Contrastive Learning Network on Low-Quality Data",
    "Fine-Granularity Face Sketch Synthesis",
    "Dynamic Endoscopy Reconstruction via Dual-Domain Deformation Model",
    "SemReg: Semantics Constrained Point Cloud Registration",
    "Noise4Denoise: Leveraging Noise for Unsupervised Point Cloud Denoising",
]


def ax_query(t):
    url = ("http://export.arxiv.org/api/query?search_query=%s&max_results=5"
           % urllib.parse.quote('ti:"%s"' % t))
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode('utf-8', 'ignore')


if __name__ == '__main__':
    for t in TITLES:
        try:
            xml = ax_query(t)
            ids = re.findall(r'<id>http://arxiv.org/abs/([^<]+)</id>', xml)
            ts = re.findall(r'<entry>.*?<title>(.*?)</title>', xml, re.S)
            print('Q: %s' % t)
            if not ids:
                print('   no arxiv result')
            for aid, at in zip(ids, ts):
                print('   %-18s %s' % (aid, re.sub(r'\s+', ' ', at).strip()[:110]))
        except Exception as e:
            print('Q: %s  ERR %r' % (t, e))

    print('\n--- homepage link dump ---')
    try:
        html, _ = (lambda: (None, None))()
        req = urllib.request.Request('http://www.xuequanlu.com/',
                                     headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            html = r.read().decode('utf-8', 'ignore')
        hrefs = re.findall(r'<a[^>]+href="([^"]*)"', html)
        for h in hrefs:
            print('  A:', h)
        print('total anchors', len(hrefs))
    except Exception as e:
        print('homepage err', repr(e))
