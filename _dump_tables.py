# -*- coding: utf-8 -*-
"""Read tables + paragraphs of template docx, locate 'Project description'."""
import sys
sys.stdout.reconfigure(encoding="utf-8")

from docx import Document

SRC = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE Faculty Scholarship Application_AY25(1).docx"
doc = Document(SRC)

print("=== TABLES ===")
for ti, table in enumerate(doc.tables):
    print(f"\n--- table {ti}: rows={len(table.rows)} cols={len(table.columns)} ---")
    for ri, row in enumerate(table.rows):
        cells = [c.text.strip().replace("\n", " / ") for c in row.cells]
        seen = []
        for c in cells:
            if not seen or seen[-1] != c:
                seen.append(c)
        line = " || ".join(seen)
        if line:
            print(f"[r{ri}] {line[:300]}")
