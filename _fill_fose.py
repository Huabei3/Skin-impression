# -*- coding: utf-8 -*-
"""临时脚本：把 Beijia Qin 的 Agentic ISP Tuning 内容填入 FOSE 模板副本"""
import docx, re

PATH = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE_Application_BeijiaQin_AgenticISP.docx"
doc = docx.Document(PATH)

def clear_cell(cell):
    for p in list(cell.paragraphs):
        p._element.getparent().remove(p._element)

def set_cell(cell, blocks):
    """blocks: list of (text, bold) or (text, bold, italic)"""
    clear_cell(cell)
    for b in blocks:
        text, bold = b[0], b[1]
        italic = b[2] if len(b) > 2 else False
        p = cell.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
        run.italic = italic

def count_words(text):
    return len(re.findall(r"[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*", text))

# ============ Table 2: Details of the student candidate ============
t2 = doc.tables[2]
# R1 Student Name
set_cell(t2.rows[1].cells[1], [("Beijia Qin", False)])
# R4 Bachelor
set_cell(t2.rows[4].cells[1], [("Zhejiang University, China", False)])
set_cell(t2.rows[4].cells[2], [("BEng (Optoelectronic Science and Engineering)", False)])
# R5 Master
set_cell(t2.rows[5].cells[1], [("Zhejiang University, China", False)])
set_cell(t2.rows[5].cells[2], [("MSc (Computer Science)", False)])

# R8 Supporting statement for the candidate (<500 words)
supporting = [
    ("I am Beijia Qin, an MSc student in Computer Science at Zhejiang University, with a prior background in Optoelectronic Science and Engineering. My research centres on facial beauty prediction and skin appearance modelling. I designed, built, and evaluated the \u201cSkin Preference Dataset\u201d: 48 high-quality facial images, 21 observers, and 54,432 pairwise preference ratings across 10 skin-quality attributes, covering four ethnicities (Caucasian, Asian, South Asian, African). This involved multi-stream fusion architectures built on ResNet50 and MobileNetV3 with attention modules, and rigorous n-drop and A/B cross-validation with parameter fitting in MATLAB.", False),
    ("Beyond modelling, I have developed a disciplined experimental pipeline: dataset splitting with strict no-subject-leakage verification, checkpoint management with best-model selection by validation Pearson correlation, and full dataset integrity audits before every training run. This rigour transfers directly to the large-scale data synthesis and benchmark construction proposed here.", False),
    ("This background maps onto the proposed project in three concrete ways. First, my expertise in perceptual image quality and subjective preference modelling is exactly what the diagnosis module and the preference-aligned verification loop require. Second, the 54,432 human preference ratings I collected are a unique asset for reinforcement-learning-based alignment that most automatic ISP tuning works lack. Third, my experience in controlled data engineering (no-leak splits, integrity audits) is the foundation for synthesising high-quality ISP tuning instruction pairs.", False),
    ("I am drawn to Prof. Guoping Qiu's group for its strong record in perceptual image quality and aesthetic assessment, including vision-language modelling for image quality assessment and perception-decision-action systems for smart photography \u2014 precisely the intellectual context for making automatic ISP tuning explainable and human-aligned.", False),
    ("Through this PhD I aim to build a system that speaks the language of both imaging engineers and human observers, and to contribute open benchmarks and an explainable auto-tuning framework to the community.", False),
]
set_cell(t2.rows[8].cells[0], supporting)
wc_s = count_words(" ".join(b[0] for b in supporting))
print("Supporting statement word count:", wc_s)

# ============ Table 3: Details of the proposed PhD project ============
t3 = doc.tables[3]
# R1 Project Title
set_cell(t3.rows[1].cells[1], [("Diagnosis-Driven Agentic Image Signal Processing (ISP) Tuning for Human-Perceptual Quality", True)])

# R3 Project description (<500 words)
desc = [
    ("Mobile and camera image signal processing (ISP) pipelines are still tuned largely by manual, trial-and-error engineering. Two families of automatic ISP tuning exist, and both fall short of what a human ISP engineer does. Numerical / RL-based methods (e.g., AdaptiveISP, ReconfigISP) search parameters or even pipeline architectures automatically, but they are black-box: they never explain what is wrong with an image, they optimise detection accuracy or reconstruction quality rather than human perception, and AdaptiveISP even deliberately desaturates images in low light to gain detection mAP. LLM-based methods (e.g., HA-ISP, Sony's language-based color tuning) can reason in natural language but only tune hyper-parameters of a fixed pipeline; they cannot locate, replace, or re-order modules, and their feedback is internal metrics without module-level attribution. No existing system can answer the three questions an ISP engineer asks: What is wrong with this image? Which module is responsible? Is it fixed after my change?", False),
    ("Goal. This project develops a diagnosis-driven agentic ISP tuning system that closes the loop from multidimensional quality diagnosis (what is wrong, in natural language) to module attribution (which ISP module is responsible) to autonomous action (tune / replace / re-order the responsible module, with an auditable reason) to human-preference verification (was the defect truly fixed).", False),
    ("Significance and novelty. Existing work solves the two halves separately \u2014 interpretable quality assessment at the distortion level (AgenticIQA, SLIQUE) and black-box ISP configuration search (AdaptiveISP, ReconfigISP). Nobody connects them. Our novelty is the first pipeline that (i) attributes distortion-level defects to specific ISP modules (e.g., \u201cAWB is biased warm, causing skin-tone distortion\u201d, not merely \u201ccolour cast\u201d); (ii) drives module-level action by LLM reasoning with human-readable justifications; and (iii) verifies fixes against large-scale human preference data (48 images / 54,432 preference ratings across 10 skin-quality attributes), keeping the human in the loop.", False),
    ("Impact. The system would convert ISP tuning from a manual bottleneck into an explainable, preference-aligned process, directly benefiting camera vendors, computational photography, and perceptual image quality research.", False),
    ("Methodology. RQ1 Diagnosis and Attribution: fine-tune a multimodal LLM to produce multidimensional quality scores and module-level attributions, using public IQA corpora (TADAC, AgenticIQA-200K, KonIQ-10k) enriched with our 10-attribute subjective ratings. RQ2 Action: fine-tune an LLM agent (LoRA; SFT then RL) that outputs module operations from diagnoses, supervised by instruction pairs synthesized with a differentiable ISP simulator under controlled single-module perturbation. RQ3 Verification: verify each fix with multidimensional IQA plus human preference; use competitive/reference-image gaps only as a sanity check and style anchor.", False),
]
set_cell(t3.rows[3].cells[0], desc)
wc_d = count_words(" ".join(b[0] for b in desc))
print("Project description word count:", wc_d)

# R5 Project plan and expected research outputs (<500 words)
plan = [
    ("Funding covers 36 months, followed by a few months to finalise papers and the thesis (total 42 months).", False),
    ("WP1: Multimodal Diagnosis and Module Attribution (Months 1\u201312). Milestones: curate IQA corpora and our 10-attribute subjective dataset; fine-tune the diagnosis module (SFT); build a module-attribution benchmark (defect \u2192 responsible module). Deliverables: an open benchmark with module-level attribution annotations; a paper \u201cMultidimensional Quality Diagnosis and ISP Module Attribution via Multimodal LLMs\u201d submitted to IEEE Transactions on Computational Imaging (Month 14).", False),
    ("WP2: Differentiable ISP Simulator and Instruction-Pair Synthesis (Months 7\u201318). Milestones: integrate open differentiable ISP bases (Infinite-ISP / ReconfigISP proxy); implement controlled single-module perturbation (fix all modules, perturb one) to synthesise (diagnosis, action, reason, result-image) quadruples. Deliverables: a data-synthesis toolkit for ISP tuning instruction pairs; paper \u201cLarge-Scale Instruction Synthesis for LLM-Based ISP Tuning\u201d submitted to Optics Express (Month 18).", False),
    ("WP3: LLM Action Generator and Preference-Aligned Verification (Months 13\u201324). Milestones: SFT the action generator on synthesized instructions; apply RL with multidimensional-IQA and preference rewards (54,432 ratings); build the fix-verification loop. Deliverables: a working agentic tuning prototype; paper \u201cDiagnosis-Driven Agentic ISP Tuning with Human-Preference Alignment\u201d submitted to IEEE Transactions on Image Processing (Month 26).", False),
    ("WP4: System Integration, Benchmark and Thesis (Months 25\u201342). Milestones: end-to-end closed-loop evaluation on unseen scenes and unseen parameter/module combinations; cross-domain analysis against AdaptiveISP/ReconfigISP; finalise papers and thesis. Deliverables: open-source system and benchmark; paper \u201cBenchmarking Explainable Automatic ISP Tuning\u201d (Month 34); PhD thesis (Months 35\u201342).", False),
    ("Gantt overview: WP1 M1-12; WP2 M7-18; WP3 M13-24; WP4 M25-42. No high-end external instruments are required beyond university GPU clusters; no extra contractors are needed.", False),
]
set_cell(t3.rows[5].cells[0], plan)
wc_p = count_words(" ".join(b[0] for b in plan))
print("Project plan word count:", wc_p)

# R7 Training and supervision plan (<500 words)
train = [
    ("Supervisory team expertise. Prof. Guoping Qiu's group works on computational visual media, image quality assessment and aesthetics \u2014 highly relevant foundations: vision-language modelling of content, distortion and appearance for IQA (SLIQUE, IEEE JSTSP 2025), and quality-guided perception-decision-action systems for smart photography (SPAS, CVPR 2025). This provides the exact expertise needed for the diagnosis and preference-alignment components.", False),
    ("Student development. The project trains the student across three intersecting disciplines: perceptual image quality, ISP/imaging algorithms, and LLM/agentic systems. Regular weekly supervision, journal-club participation, and conference attendance (CVPR / ICCV / ICIP) are planned. Training in differentiable rendering, efficient fine-tuning (LoRA/RL), and scientific writing will be arranged via the university's PhD programmes and online courses.", False),
    ("Timeline. The student is expected to complete annual reviews on time and finalise the thesis within 3\u20134 years, consistent with the 42-month plan above.", False),
]
wc_t = count_words(" ".join(b[0] for b in train))
train.append((f"Word Count = [ {wc_t} / 500 ]", False, True))
set_cell(t3.rows[7].cells[0], train)
print("Training word count:", wc_t)

OUT = PATH.replace("_AgenticISP.docx", "_AgenticISP_filled.docx")
doc.save(OUT)
print("SAVED:", OUT)
