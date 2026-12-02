# -*- coding: utf-8 -*-
"""OCR 识别 JD PDF 渲染页（临时脚本）"""
import os
from rapidocr_onnxruntime import RapidOCR

ocr = RapidOCR()
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_jd_pages")
for i in range(1, 5):
    p = os.path.join(base, f"page_{i}.png")
    result, _ = ocr(p)
    print(f"\n{'='*60}\nPAGE {i}\n{'='*60}")
    if result:
        for box, txt, conf in result:
            print(txt)
