# -*- coding: utf-8 -*-
"""Generate Project description docx, paragraph structure aligned with template."""
import sys, re
sys.stdout.reconfigure(encoding="utf-8")

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

OUT = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\Project_Description_AgenticISP.docx"

def wc(t):
    return len(re.findall(r"\S+", t))

# ---------------- content (template-aligned) ----------------
PARAS = [
    # p0: intro — This project focuses on... background... limitations... risks  (~53)
    "This project focuses on automatic ISP tuning for mobile camera images. "
    "The background shows that traditional tuning methods rely heavily on manual expertise and cannot adapt to diverse scenes and devices. "
    "They also lack robustness, efficiency, and interpretability. "
    "The growing complexity of imaging pipelines has made manual tuning slower and costlier, limiting achievable image quality.",
    # p1: goal (~59)
    "The goal of this project is to develop an intelligent agentic system for automatic ISP tuning driven by multimodal quality diagnosis. "
    "It aims to locate faulty modules, select the best algorithms and parameters, and verify fixes against human preference. "
    "The framework will deliver fast, accurate, and interpretable tuning for real-world applications like smartphone photography, computational imaging, and visual quality enhancement.",
    # p2: significance (~42)
    "The project is significant because it addresses the long-standing bottleneck of manual ISP tuning. "
    "It proposes novel solutions to automate module-level fault attribution, exploit simulator-generated training data at scale, and align tuning decisions with human preference. "
    "It also makes automatic tuning results understandable and trustworthy.",
    # p3: novelty — 4 innovations (~84)
    "This project proposes a new way to automate ISP tuning through diagnosis-driven agentic learning. "
    "It introduces a multimodal diagnosis module that localizes faulty ISP modules and outputs per-module fault probabilities. "
    "It develops a differentiable ISP simulator that perturbs one module at a time to synthesize instruction pairs at scale. "
    "It designs a numerical retrieval module that searches candidate algorithms for the diagnosed module. "
    "It also aligns tuning actions with human preference through reinforcement learning, producing human-readable explanations for every adjustment.",
    # p4: impact (~52)
    "This research can greatly improve camera image quality by making ISP tuning automatic and adaptive. "
    "It can also reduce the expertise barrier in computational imaging, allowing engineers to focus on creative tasks. "
    "The explainable design makes tuning decisions transparent and trustworthy. "
    "Finally, it helps build AI systems that users can understand and verify.",
    # --- sub-goal 1 ---
    "Multimodal quality diagnosis and module attribution.",                       # title (~6)
    "A vision-language model diagnoses image quality across multiple dimensions and localizes the responsible ISP module with per-module fault probabilities.",  # (~17)
    "Trained on simulator-generated data with module-level labels, it will provide accurate and interpretable diagnosis for downstream tuning.",              # (~18)
    # --- sub-goal 2 ---
    "Simulator-based instruction-pair synthesis.",                                 # title (~5)
    "The simulator perturbs one module at a time while freezing all others.",      # (~12)
    "Each perturbation generates diagnosis, action, reasoning, and result-image quadruples that feed downstream model training at scale.",                  # (~19)
    # --- sub-goal 3 ---
    "Diagnosis-driven retrieval of tuning actions.",                               # title (~6)
    "Given the most likely faulty module, a numerical search selects the best algorithm and parameters from a candidate library.",                         # (~16)
    "The retrieval objective combines perceptual metrics, ensuring fixes that are both effective and visually pleasant.",                                  # (~18)
    # --- sub-goal 4 ---
    "Human-preference-aligned action generation.",                                 # title (~5)
    "An action generator reads the diagnosis, decides which module to tune, and emits instructions with human-readable reasons.",                         # (~16)
    "Reinforcement learning aligns tuning decisions with human preference, and a fix-verification loop confirms defects are truly removed.",              # (~18)
]

total = sum(wc(p) for p in PARAS)

# ---------------- build docx ----------------
doc = Document()
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(11)

h = doc.add_heading("a. Project description (<500 words)", level=1)

for i, p in enumerate(PARAS):
    para = doc.add_paragraph()
    run = para.add_run(p)
    if i in (5, 8, 11, 14):  # sub-goal titles
        run.bold = True
    para.paragraph_format.space_after = Pt(6)

doc.add_paragraph()
wc_para = doc.add_paragraph(f"Word Count = [ {total} / 500]")
wc_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT

doc.save(OUT)
print("SAVED:", OUT)
print("TOTAL WORDS:", total)
for i, p in enumerate(PARAS):
    print(f"[p{i:2d}] {wc(p):3d}w  {p[:60]}")
