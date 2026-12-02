# -*- coding: utf-8 -*-
"""Generate Gantt Overview PNG for the RP (WP1-4)."""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

OUT = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\Gantt_Overview.png"

# (label, start_month, end_month, color)
WPS = [
    ("WP1  Multimodal Quality Diagnosis & Module Attribution", 1, 12, "#4C72B0"),
    ("WP2  Large-Scale Instruction Synthesis & Retrieval Module", 7, 18, "#DD8452"),
    ("WP3  Preference-Aligned Agent Training & Fix-Verification", 13, 24, "#55A868"),
    ("WP4  System Integration, Benchmarking & Thesis", 25, 42, "#C44E52"),
]

# milestone: (month, line1, line2)
MILESTONES = [
    (14, "Paper 1", "IEEE TCI"),
    (18, "Paper 2", "Opt. Express"),
    (26, "Paper 3", "IEEE TIP"),
    (34, "Paper 4", "Benchmark"),
    (42, "PhD thesis", "(35-42)"),
]

fig, ax = plt.subplots(figsize=(14.5, 5.6), dpi=200)

ylabels = [w[0] for w in WPS]
ypos = list(range(len(WPS) - 1, -1, -1))  # 3..0

# ---- month grid ----
for m in range(1, 43):
    ax.axvline(m, color="#DDDDDD", linewidth=0.6, zorder=1)

# ---- WP bars ----
for i, (label, start, end, color) in enumerate(WPS):
    y = ypos[i]
    ax.barh(y, end - start + 1, left=start - 0.5, height=0.62,
            color=color, alpha=0.92, edgecolor="white", linewidth=1.2, zorder=3)
    ax.text((start + end) / 2, y, f"M{start}-M{end}",
            va="center", ha="center", fontsize=10, fontweight="bold",
            color="white", zorder=4)

# ---- milestones ----
top_y = max(ypos) + 1.0
for m, l1, l2 in MILESTONES:
    ax.plot([m], [top_y], marker="D", markersize=7, color="#333333", zorder=5)
    ax.axvline(m, color="#333333", linestyle=(0, (4, 3)), linewidth=0.9, alpha=0.55, zorder=2)
    ax.text(m, top_y + 0.45, l1, ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#333333")
    ax.text(m, top_y - 0.55, l2, ha="center", va="top", fontsize=8, color="#555555")

# ---- axes ----
ax.set_xlim(0.5, 42.5)
ax.set_ylim(-0.9, top_y + 1.15)
ax.set_xticks(range(1, 43))
ax.set_xticklabels([f"M{i}" for i in range(1, 43)], fontsize=7.5)
ax.set_yticks(ypos)
ax.set_yticklabels(ylabels, fontsize=10, fontweight="bold")
ax.tick_params(axis="y", length=0)
ax.tick_params(axis="x", length=3)
ax.set_xlabel("Months since project start", fontsize=11)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.spines["left"].set_visible(False)
ax.spines["bottom"].set_visible(True)

# ---- title & caption ----
ax.set_title("Gantt Overview - Diagnosis-Driven Agentic ISP Tuning (42 months)",
             fontsize=13, fontweight="bold", pad=38)
ax.text(0.5, top_y + 0.45, "Paper submission milestones", fontsize=9,
        color="#333333", style="italic", ha="center", va="bottom",
        transform=ax.get_yaxis_transform(), clip_on=False)

fig.text(0.5, 0.015,
         "Funding covers 36 months; Months 35-42 finalise papers and the PhD thesis. "
         "WP2 starts M7 (depends on WP1 diagnosis v1); WP3 starts M13 (after WP2 data is ready).",
         ha="center", fontsize=8.5, color="#666666")

fig.tight_layout(rect=[0, 0.04, 1, 1])
fig.savefig(OUT, dpi=200, bbox_inches="tight", facecolor="white")
print("SAVED:", OUT)
