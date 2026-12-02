# -*- coding: utf-8 -*-
"""Extract full Project description cell paragraphs + word counts."""
import sys, re
sys.stdout.reconfigure(encoding="utf-8")

from docx import Document

SRC = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE Faculty Scholarship Application_AY25(1).docx"
doc = Document(SRC)

def wc(t):
    return len(re.findall(r"\S+", t))

table = doc.tables[3]
for ri in (2, 3):
    cell = table.rows[ri].cells[1]
    print(f"\n===== CELL row{ri} — paragraphs: {len(cell.paragraphs)} =====")
    for pi, p in enumerate(cell.paragraphs):
        t = p.text
        print(f"\n--- p{pi} | style={p.style.name} | words={wc(t)} | chars={len(t)} ---")
        print(t)
