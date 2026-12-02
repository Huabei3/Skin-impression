# -*- coding: utf-8 -*-
"""Extract template docx paragraphs + word counts to find the Project description section."""
import sys
sys.stdout.reconfigure(encoding="utf-8")

from docx import Document

SRC = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE Faculty Scholarship Application_AY25(1).docx"
doc = Document(SRC)

paras = []
for i, p in enumerate(doc.paragraphs):
    t = p.text.strip()
    if not t:
        continue
    style = p.style.name if p.style else ""
    paras.append((i, style, t))

# Print all paragraphs with index so we can locate "Project description"
for i, style, t in paras:
    n = len(t)
    preview = t[:90].replace("\n", " ")
    print(f"[{i:3d}] ({style}) [{n:4d}] {preview}")
