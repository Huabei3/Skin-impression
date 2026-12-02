# -*- coding: utf-8 -*-
"""提取论文 docx 与评审 doc 的全文文本"""
import os, sys
import docx

OUT_DIR = r"D:\work\VIVOSkinExpe\thesis\paper\_extracted"
os.makedirs(OUT_DIR, exist_ok=True)

# ---------- 1. 论文 docx ----------
thesis_path = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究8.12修改外审意见2_1.docx"
d = docx.Document(thesis_path)

lines = []
# 段落
for i, p in enumerate(d.paragraphs):
    txt = p.text.strip()
    if txt:
        lines.append(f"[P{i}] {txt}")

# 表格
for ti, t in enumerate(d.tables):
    lines.append(f"=== TABLE {ti} ({len(t.rows)} rows x {len(t.columns)} cols) ===")
    for ri, row in enumerate(t.rows):
        cells = []
        seen = set()
        for c in row.cells:
            if id(c._tc) not in seen:
                seen.add(id(c._tc))
                cells.append(c.text.strip().replace("\n", " "))
        lines.append(f"  R{ri}: " + " | ".join(cells))

with open(os.path.join(OUT_DIR, "thesis_text.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print(f"thesis: {len(d.paragraphs)} paras, {len(d.tables)} tables -> {len(lines)} lines")

# ---------- 2. 外审意见 .doc (win32com 转 docx) ----------
doc_path = r"D:\work\VIVOSkinExpe\thesis\paper\模板文件\秦蓓嘉_浙江大学硕士学位论文（实践成果）评审修改后申请答辩表.doc"
docx_out = os.path.join(OUT_DIR, "review_form.docx")

import win32com.client
word = win32com.client.Dispatch("Word.Application")
word.Visible = False
word.DisplayAlerts = 0
try:
    wd = word.Documents.Open(doc_path, ReadOnly=True)
    wd.SaveAs2(docx_out, FileFormat=16)  # 16 = wdFormatXMLDocument (docx)
    wd.Close(False)
finally:
    word.Quit()
print("converted .doc ->", docx_out)

d2 = docx.Document(docx_out)
lines2 = []
for i, p in enumerate(d2.paragraphs):
    txt = p.text.strip()
    if txt:
        lines2.append(f"[P{i}] {txt}")
for ti, t in enumerate(d2.tables):
    lines2.append(f"=== TABLE {ti} ({len(t.rows)} rows x {len(t.columns)} cols) ===")
    for ri, row in enumerate(t.rows):
        cells = []
        seen = set()
        for c in row.cells:
            if id(c._tc) not in seen:
                seen.add(id(c._tc))
                cells.append(c.text.strip().replace("\n", " "))
        lines2.append(f"  R{ri}: " + " | ".join(cells))

with open(os.path.join(OUT_DIR, "review_text.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines2))
print(f"review: {len(d2.paragraphs)} paras, {len(d2.tables)} tables -> {len(lines2)} lines")
