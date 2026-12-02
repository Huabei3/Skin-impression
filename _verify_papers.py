# -*- coding: utf-8 -*-
"""Search key claims in the 4 papers to verify the user's innovation statement."""
import sys, re
sys.stdout.reconfigure(encoding="utf-8")
import pdfplumber

PAPERS = {
    "HA-ISP": (r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\01_HA-ISP Towards Human-Aligned Automatic ISP Hyperparameter Tuning.pdf",
               ["hyperparameter", "fixed", "module", "explain", "reason", "natural language", "limitation"]),
    "Sony-Lang": (r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\06_Language-based Color ISP Tuning.pdf",
                  ["CCM", "color correction", "manually", "select", "pre-defined", "block"]),
    "ReconfigISP": (r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\ReconfigISP Reconfigurable Camera Image Processing Pipeline.pdf",
                    ["proxy", "differentiable", "search", "NAS", "reason", "explanation", "language"]),
    "AdaptiveISP": (r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers\08_AdaptiveISP Learning an Adaptive Image Signal Processor for Camera Image Quality Improvement.pdf",
                    ["reinforcement", "greedy", "stage", "search", "explain", "reasoning", "interpret", "language"]),
}

def norm(t):
    return re.sub(r"\s+", " ", t)

for name, (path, kws) in PAPERS.items():
    print("=" * 90)
    print(f"### {name} ###")
    full = []
    try:
        with pdfplumber.open(path) as pdf:
            for p in pdf.pages:
                t = p.extract_text() or ""
                full.append(t)
    except Exception as e:
        print("ERROR:", e)
        continue
    text = norm(" ".join(full))
    for kw in kws:
        idxs = [m.start() for m in re.finditer(re.escape(kw), text, re.IGNORECASE)]
        shown = 0
        for i in idxs:
            ctx = text[max(0, i - 120):i + 220]
            print(f"\n  [KW: {kw}] ...{ctx}...")
            shown += 1
            if shown >= 3:
                break
    print()
