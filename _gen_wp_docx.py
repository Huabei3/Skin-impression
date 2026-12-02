# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding='utf-8')

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

OUT = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\RP_WP_Milestones_Deliverables_EN.docx"

doc = Document()

# ---------- base style ----------
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(11)

def h1(text):
    p = doc.add_heading(text, level=1)
    return p

def h2(text):
    p = doc.add_heading(text, level=2)
    return p

def bullet(text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
    p.add_run(text)
    return p

def plain(text, bold=False, italic=False, size=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    return p

# ---------- Title ----------
t = doc.add_heading("Research Proposal — Work Packages: Milestones and Deliverables", level=0)
plain("Project: Diagnosis-Driven Agentic ISP Tuning for Human-Perceptual Quality", bold=True)
plain("Candidate: Beijia Qin     |     Proposed Supervisor: Prof. Guoping Qiu")
plain("Version: Rev 2 (architecture revision, 28 August 2026) — three-layer system: diagnosis \u2192 action generator \u2192 retrieval module; simulator-based data generation front-loaded into WP1.", italic=True, size=9)
doc.add_paragraph()

# ---------- WP1 ----------
h1("Work Package 1: Multimodal Quality Diagnosis and Module Attribution (Months 1\u201312)")
h2("Aim")
plain("Build a diagnosis module (a vision-language model) that, given an image, outputs (i) per-dimension quality scores, (ii) a natural-language diagnosis, and (iii) a per-module fault probability distribution (multi-label), together with an open module-attribution benchmark.")
h2("Milestones")
bullet("Build a simulator-based data-generation harness: perturb one ISP module at a time (swap algorithms / vary parameters while freezing all others), and record module-output images, end-to-end output images, per-stage IQA metrics, with the perturbed module recorded as ground-truth label.")
bullet("Curate open IQA corpora (TADAC, KonIQ-10k, AgenticIQA-200K) and the applicant's 10-attribute subjective dataset (48 images / 54,432 preference ratings); unify formats and split data without scene leakage.")
bullet("Fine-tune the diagnosis module (open VLM backbone, e.g. Qwen-VL / InternVL, + LoRA) via supervised fine-tuning: input = image (+ optional text prompt, e.g. \u201cplease diagnose from the skin-tone perspective\u201d); output = per-dimension quality scores, natural-language diagnosis, and per-module fault probabilities.")
h2("Deliverables")
bullet("Trained diagnosis module (VLM weights) providing multi-dimensional quality scores, language diagnosis, and module-attribution probabilities.")
bullet("An open module-attribution benchmark with expert-annotated \u201cdefect \u2192 responsible module\u201d labels and a standardised split / evaluation protocol.")
bullet("Paper 1: \u201cMultidimensional Quality Diagnosis and ISP Module Attribution via Multimodal LLMs\u201d, submitted to IEEE Transactions on Computational Imaging (Month 14).")

doc.add_paragraph()

# ---------- WP2 ----------
h1("Work Package 2: Large-Scale Instruction Synthesis and Retrieval Module (Months 7\u201318)")
h2("Aim")
plain("Create the data and execution layers of the system: an instruction-pair synthesis pipeline feeding an action generator, and a numerical Retrieval Module that searches the candidate algorithm library for the best algorithm and parameters for the diagnosed module.")
h2("Milestones")
bullet("Scale up the simulator to synthesise instruction quadruples (diagnosis text, action, reasoning, result image) via controlled single-module perturbation (freeze all modules, perturb one).")
bullet("Implement the Retrieval Module: given the highest-probability faulty module from the diagnosis, search a candidate algorithm library for the best algorithm and parameters under a numerical objective (perceptual / IQA scores).")
bullet("Implement the Action Generator (LLM): read the diagnosis output and emit structured instructions to the Retrieval Module (which module to work on, search bounds, replace vs tune) plus a human-readable reason; initial SFT on expert demonstrations and retriever experience replay.")
h2("Deliverables")
bullet("An open data-synthesis toolkit for ISP tuning instruction pairs.")
bullet("A working Retrieval Module prototype (module \u2192 best algorithm + parameters).")
bullet("Paper 2: \u201cLarge-Scale Instruction Synthesis for LLM-Based ISP Tuning\u201d, submitted to Optics Express (Month 18).")

doc.add_paragraph()

# ---------- WP3 ----------
h1("Work Package 3: Preference-Aligned Agent Training and Fix-Verification (Months 13\u201324)")
h2("Aim")
plain("Train the Action Generator end-to-end and build the closed fix-verification loop, using human preference as the final verification of whether a defect was truly fixed.")
h2("Milestones")
bullet("RL fine-tuning of the Action Generator with a compound reward: multidimensional-IQA improvement, human-preference score (54,432 ratings), search efficiency (fewer steps), and fix success.")
bullet("Build the fix-verification loop: after each fix, re-diagnose the image and confirm the original defect is reduced or removed; stop when fixed, otherwise iterate.")
h2("Deliverables")
bullet("A working agentic ISP-tuning prototype (diagnosis \u2192 action \u2192 retrieval \u2192 verification).")
bullet("Paper 3: \u201cDiagnosis-Driven Agentic ISP Tuning with Human-Preference Alignment\u201d, submitted to IEEE Transactions on Image Processing (Month 26).")

doc.add_paragraph()

# ---------- WP4 ----------
h1("Work Package 4: System Integration, Benchmarking and Thesis (Months 25\u201342)")
h2("Aim")
plain("Integrate all modules into an end-to-end closed-loop system, benchmark it against existing automatic ISP tuning methods and human engineers, and finalise the thesis.")
h2("Milestones")
bullet("End-to-end closed-loop evaluation on unseen scenes and unseen parameter/module combinations (testing generalisation, not memorisation).")
bullet("Comparative evaluation against AdaptiveISP / ReconfigISP and baseline human-engineer performance across six metric families: fix effectiveness, attribution accuracy, success rate, efficiency (steps / time), generalisation, and human trust.")
bullet("Finalise papers and the PhD thesis.")
h2("Deliverables")
bullet("Open-source system and benchmark with evaluation protocol and baselines.")
bullet("Paper 4: \u201cBenchmarking Explainable Automatic ISP Tuning\u201d (Month 34).")
bullet("PhD thesis (Months 35\u201342).")

doc.add_paragraph()

# ---------- Timeline note ----------
h1("Timeline and Gantt Overview")
plain("Gantt overview: WP1 M1\u201312; WP2 M7\u201318; WP3 M13\u201324; WP4 M25\u201342. Funding covers 36 months, followed by a few months to finalise papers and the thesis (42 months in total). No high-end external instruments are required beyond university GPU clusters; no additional contractors are needed.")

doc.save(OUT)
print("SAVED:", OUT)
