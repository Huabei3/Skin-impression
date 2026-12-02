# -*- coding: utf-8 -*-
"""临时脚本：提取 AdaptiveISP / ReconfigISP 论文文本（仅供本轮分析，用完即删）"""
import os, sys

BASE = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers"
OUT = r"d:\work\VIVOSkinExpe\deepskin\_pdf_extract2"
os.makedirs(OUT, exist_ok=True)

targets = {
    "AdaptiveISP": r"08_AdaptiveISP Learning an Adaptive Image Signal Processor for Camera Image Quality Improvement.pdf",
    "ReconfigISP": r"ReconfigISP Reconfigurable Camera Image Processing Pipeline.pdf",
}

def extract(pdf_path):
    text = ""
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(pdf_path)
        for page in doc:
            text += page.get_text() + "\n"
        return text, "fitz"
    except ImportError:
        pass
    try:
        import pypdf
        reader = pypdf.PdfReader(pdf_path)
        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"
        return text, "pypdf"
    except ImportError:
        pass
    try:
        from pdfminer.high_level import extract_text as pm_extract
        return pm_extract(pdf_path), "pdfminer"
    except ImportError:
        return "", "none"

for name, fname in targets.items():
    path = os.path.join(BASE, fname)
    if not os.path.exists(path):
        print(f"[MISS] {name}: {path}")
        continue
    text, lib = extract(path)
    print(f"[{name}] lib={lib} chars={len(text)}")
    out = os.path.join(OUT, f"{name}.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
print("DONE")
