# -*- coding: utf-8 -*-
"""Finish the 5 remaining papers."""
import os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, safe_name, download, fetch, arxiv_search, norm  # noqa

JOBS = [
    ("A", 2, "GenColor: Generative and Expressive Color Enhancement with Pixel-Perfect Texture Preservation",
     ["https://proceedings.neurips.cc/paper_files/paper/2025/file/9ad996b5c45130de2bc00b60d8607904-Paper-Conference.pdf"]),
    ("B", 2, "Personalized Image Editing in Text-to-Image Diffusion Models",
     ["https://proceedings.neurips.cc/paper_files/paper/2025/file/f503d55f1b711673591c88e943c59695-Paper-Conference.pdf",
      "https://arxiv.org/pdf/2511.05616"]),
    ("C", 3, "SeHDR: Single-Exposure HDR Scene Reconstruction via 3D Gaussian Bracketing",
     ["https://arxiv.org/pdf/2509.20400"]),
]

# ---- part 1: known URLs ----
os.makedirs(DEST, exist_ok=True)
for grp, num, title, urls in JOBS:
    path = os.path.join(DEST, safe_name(grp, num, title))
    if os.path.exists(path) and os.path.getsize(path) > 20000:
        print('%s%02d exists' % (grp, num), flush=True)
        continue
    for u in urls:
        ok, info = download(u, path, referer=u)
        print('%s%02d %s %s <- %s' % (grp, num, 'OK ' if ok else 'FAIL', info, u), flush=True)
        if ok:
            break
        time.sleep(2)

# ---- part 2: A01 hunt ----
print('\n--- A01 hunt ---', flush=True)
a01 = "Steering Diffusion Models via Color-Activating Noise Patches for Controllable Image Synthesis"
for c in arxiv_search(a01):
    print('arxiv sim=%.2f %s %s' % (c['sim'], c['id'], c['title'][:80]), flush=True)
for url in ["https://kkbless.github.io/",
            "https://www.realtimerendering.com/kesen/siga2025Papers.htm",
            "https://www.realtimerendering.com/kesen/siga2026Papers.htm"]:
    try:
        html = fetch(url)
        for key in ('Color-Activating', 'Noise Patches', 'Steering Diffusion'):
            for m in re.finditer(re.escape(key), html):
                s = max(0, m.start() - 600)
                seg = html[s:m.start() + 600]
                links = re.findall(r'href="([^"]+)"', seg)
                print('[%s] %s' % (url.split('/')[-1] or url, key), flush=True)
                print('    ...%s...' % re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', seg))[:300], flush=True)
                print('    links:', [l for l in links if not l.startswith('#')][:8], flush=True)
                break
    except Exception as e:
        print('[%s] ERR %r' % (url, e), flush=True)
    time.sleep(2)

# ---- part 3: C10 diglib bitstream ----
print('\n--- C10 hunt ---', flush=True)
try:
    html = fetch("https://diglib.eg.org/items/9896a124-66cc-4aa5-a3fe-fc917019af85")
    bits = re.findall(r'href="(/bitstreams/[0-9a-f-]+/download)"', html)
    print('bitstreams:', bits, flush=True)
    if bits:
        u = 'https://diglib.eg.org' + bits[0]
        path = os.path.join(DEST, safe_name('C', 10, "A Hyperspectral Space of Skin Tones for Inverse Rendering of Biophysical Skin Properties"))
        ok, info = download(u, path, referer="https://diglib.eg.org/items/9896a124-66cc-4aa5-a3fe-fc917019af85")
        print('C10 %s %s <- %s' % ('OK' if ok else 'FAIL', info, u), flush=True)
except Exception as e:
    print('C10 ERR %r' % e, flush=True)
