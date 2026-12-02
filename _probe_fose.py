# -*- coding: utf-8 -*-
"""临时脚本：探测 FOSE 模板 docx 的表格结构，用完即删"""
import docx

path = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE_Application_BeijiaQin_AgenticISP.docx"
doc = docx.Document(path)

print("=== 文档中的表格 ===")
for ti, table in enumerate(doc.tables):
    print(f"\n--- Table {ti}: rows={len(table.rows)}, cols={len(table.columns)} ---")
    for ri, row in enumerate(table.rows):
        texts = []
        for ci, cell in enumerate(row.cells):
            t = cell.text.replace("\n", " | ")[:80]
            texts.append(f"c{ci}='{t}'")
        print(f"  R{ri}: {texts}")

print("\n=== 文档正文段落（非表格）前 30 段 ===")
for i, p in enumerate(doc.paragraphs[:30]):
    t = p.text.strip()
    if t:
        print(f"  P{i}: {t[:90]}")
