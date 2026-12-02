# -*- coding: utf-8 -*-
"""附录1/附录2 交付校验：文件头 + 可打开 + 首页标题相似度。"""
import difflib, io, os, re, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST, norm, safe_name  # noqa
import fitz

APP1 = [
    (1, 'SeqRank: Sequential Ranking of Salient Objects'),
    (2, 'Language-Guided Salient Object Ranking'),
    (3, 'Inferring Attention Shifts for Salient Instance Ranking'),
    (4, 'Probabilistic Salient Object Ranking'),
    (5, 'Salient Object Ranking via Cyclical Perception-Viewing Interaction Modeling'),
    (6, 'PoseSOR: Human Pose Can Guide Our Attention'),
    (7, 'Unifying Top-down and Bottom-up Scanpath Prediction Using Transformers'),
    (8, 'Revisiting Salient Object Detection: Simultaneous Detection, Ranking, and Subitizing of Multiple Salient Objects'),
]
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

print('%-14s %-6s %-8s %-5s %-6s %s' % ('file', 'MB', 'pages', 'sim', 'verdict', 'title-head'))
print('-' * 150)
bad = []
for grp, items in (('appendix1', APP1), ('appendix2', APP2)):
    for num, title in items:
        fn = safe_name(grp, num, title)
        p = os.path.join(DEST, fn)
        if not os.path.exists(p):
            print('%-14s %-6s %-8s %-5s %-6s %s' % ('%s_%02d' % (grp, num), '-', '-', '-', 'MISSING', title[:60]))
            bad.append('%s_%02d' % (grp, num))
            continue
        mb = os.path.getsize(p) / 1e6
        head5 = open(p, 'rb').read(5)
        try:
            d = fitz.open(p)
            pages = d.page_count
            txt = ' '.join(d[i].get_text() for i in range(min(2, pages)))
            d.close()
        except Exception as e:
            print('%-14s %-6.1f %-8s %-5s %-6s %s' % ('%s_%02d' % (grp, num), mb, '-', '-', 'UNREAD', repr(e)[:40]))
            bad.append('%s_%02d' % (grp, num))
            continue
        tn = norm(title)
        tl = norm(txt)[:1200]
        sim = difflib.SequenceMatcher(None, tn, tl).ratio()
        # 也做滑窗最大相似度，避免首页大标题下有作者页眉干扰
        best = sim
        for i in range(0, max(1, len(tl) - len(tn)), 25):
            best = max(best, difflib.SequenceMatcher(None, tn, tl[i:i + len(tn) + 40]).ratio())
        v = 'OK' if (head5 == b'%PDF-' and best >= 0.70) else 'CHECK'
        if v != 'OK':
            bad.append('%s_%02d(sim=%.2f)' % (grp, num, best))
        # 抓首页最长的一行当作标题头
        cand = sorted([l.strip() for l in txt.splitlines() if len(l.strip()) > 12], key=len)
        head = cand[0][:70] if cand else ''
        print('%-14s %-6.1f %-8d %-5.2f %-6s %s' % ('%s_%02d' % (grp, num), mb, pages, best, v, head))

print('\n需要复查: %s' % (bad if bad else '无，全部通过'))
