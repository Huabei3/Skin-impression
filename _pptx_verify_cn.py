# -*- coding: utf-8 -*-
"""验证中文版 PPT 文本是否全部翻译"""
import sys
sys.stdout.reconfigure(encoding="utf-8")
from pptx import Presentation

prs = Presentation(r"D:\work\secondYearMaster\apply\cold email\slides\meeting+slides8.3Artusi_中文版.pptx")

for i, slide in enumerate(prs.slides, 1):
    texts = []
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            for para in shape.text_frame.paragraphs:
                t = "".join(r.text for r in para.runs) or para.text
                if t.strip():
                    texts.append(t)
        if shape.has_table:
            for row in shape.table.rows:
                texts.append(" | ".join(c.text for c in row.cells))
    print("=" * 60)
    print("SLIDE %d" % i)
    for t in texts:
        print("  |", t)
