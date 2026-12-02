# -*- coding: utf-8 -*-
"""打印可疑文件的首页开头（肉眼确认标题与会议）。"""
import glob, io, os, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import DEST  # noqa
import fitz

JOBS = [
    ('appendix1', 1, 'SeqRank (AAAI 2024)'),
    ('appendix1', 2, 'Language-Guided SOR (CVPR 2025)'),
    ('appendix1', 6, 'PoseSOR (ECCV 2024)'),
    ('appendix1', 5, 'SOR via Cyclical Perception-Viewing (ICLR 2026)'),
    ('appendix2', 7, 'NTIRE 2026 SR x4'),
    ('appendix2', 8, 'NTIRE 2026 Face Restoration'),
]
for g, n, label in JOBS:
    hits = glob.glob(os.path.join(DEST, '%s_%02d_*.pdf' % (g, n)))
    if not hits:
        print('=' * 100)
        print('MISSING %s_%02d  (%s)' % (g, n, label))
        continue
    f = hits[0]
    d = fitz.open(f)
    lines = [x.strip() for x in d[0].get_text().splitlines() if x.strip()]
    print('=' * 100)
    print('[%s] %s' % (label, os.path.basename(f)[:95]))
    print('    pages=%d  size=%.1fMB' % (d.page_count, os.path.getsize(f) / 1e6))
    d.close()
    for l in lines[:16]:
        print('    | %s' % l[:118])
