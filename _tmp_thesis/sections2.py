# -*- coding: utf-8 -*-
"""精确输出每个分节符所在段落的前后文 + 页眉内容"""
import os, re, zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
OUT = os.path.dirname(os.path.abspath(__file__))
f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"
z = zipfile.ZipFile(f3)
root = ET.parse(z.open("word/document.xml")).getroot()
body = root.find(f"{W}body")

texts = []
marks = []  # (idx_in_texts, sectPr element)
for el in body:
    tag = el.tag.split("}")[1]
    if tag == "p":
        t = "".join(n.text or "" for n in el.findall(f".//{W}t")).strip()
        ppr = el.find(f"{W}pPr")
        sp = ppr.find(f"{W}sectPr") if ppr is not None else None
        if sp is not None and sp.find(f"{W}pgSz") is not None:
            marks.append((len(texts), sp, t, el.get(f"{W}type")))
        texts.append(t)
    elif tag == "tbl":
        texts.append("【表格】")
sp = body.find(f"{W}sectPr")
if sp is not None:
    marks.append((len(texts), sp, "(文档末尾)", "final"))

print(f"=== 分节符位置（段落序号） ===")
for n, (i, sp, t, typ) in enumerate(marks, 1):
    before = [x for x in texts[max(0, i-4):i] if x][-3:]
    after = [x for x in texts[i:i+4] if x][:3]
    pn = sp.find(f"{W}pgNumType")
    pginfo = ""
    if pn is not None:
        pginfo = f"fmt={pn.get(f'{W}fmt')} start={pn.get(f'{W}start')}"
    brk = sp.find(f"{W}type")
    print(f"\n-- 节{n} 标记段(第{i}段, 该段文本='{t[:30]}') pgNumType[{pginfo}] 分节类型={brk.get(f'{W}val') if brk is not None else '下一頁/连续默认'}")
    print(f"   前文: {before}")
    print(f"   后文: {after}")

print("\n=== 页眉内容 ===")
for f in ["word/header1.xml","word/header4.xml","word/header5.xml","word/header7.xml"]:
    try:
        x = z.open(f).read().decode("utf-8")
    except KeyError:
        continue
    t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x))
    print(f"{f}: PAGE域={'PAGE' in x} 文本='{t}'")
