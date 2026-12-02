# -*- coding: utf-8 -*-
"""Precise verification: only the 3 most critical claims per paper."""
import sys, re
sys.stdout.reconfigure(encoding="utf-8")
import pdfplumber

def norm(t):
    return re.sub(r"\s+", " ", t)

def show(text, kws, limit=2, width=200):
    for kw in kws:
        idxs = [m.start() for m in re.finditer(re.escape(kw), text, re.IGNORECASE)]
        shown = 0
        for i in idxs:
            print(f"\n  [KW: {kw}] ...{text[max(0,i-130):i+230]}...")
            shown += 1
            if shown >= limit:
                break

jobs = [
    ("Sony-Lang", r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\06_Language-based Color ISP Tuning.pdf",
     ["CCM", "color correction", "pre-defined", "manually", "only"]),
    ("ReconfigISP", r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\ReconfigISP Reconfigurable Camera Image Processing Pipeline.pdf",
     ["DARTS", "proxy", "architecture search", "explanation", "language"]),
    ("AdaptiveISP", r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\08_AdaptiveISP Learning an Adaptive Image Signal Processor for Camera Image Quality Improvement.pdf",
     ["reinforcement", "greedy", "explanation", "language", "reason"]),
]

for name, path, kws in jobs:
    print("=" * 100)
    print(f"### {name} ###")
    full = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            full.append(p.extract_text() or "")
    text = norm(" ".join(full))
    show(text, kws)
    print()
