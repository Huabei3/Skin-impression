# -*- coding: utf-8 -*-
"""列出文档中所有 sectPr（不加过滤），并统计各处页码域缓存值"""
import zipfile, re
import xml.etree.ElementTree as ET
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"
z = zipfile.ZipFile(f3)
root = ET.parse(z.open("word/document.xml")).getroot()
body = root.find(f"{W}body")
texts, marks = [], []
for el in body:
    tag = el.tag.split("}")[1]
    if tag == "p":
        t = "".join(n.text or "" for n in el.findall(f".//{W}t")).strip()
        ppr = el.find(f"{W}pPr")
        sp = ppr.find(f"{W}sectPr") if ppr is not None else None
        if sp is not None:
            marks.append((len(texts), sp, t, sorted({c.tag.split('}')[1] for c in sp})))
        texts.append(t)
    else:
        texts.append("【表格】")
sp = body.find(f"{W}sectPr")
marks.append((len(texts), sp, "(文档末尾)", sorted({c.tag.split('}')[1] for c in sp})))
print(f"总段落 {len(texts)}，sectPr 共 {len(marks)} 个")
for n, (i, sp, t, kids) in enumerate(marks, 1):
    pn = sp.find(f"{W}pgNumType")
    pn = f"fmt={pn.get(f'{W}fmt')} start={pn.get(f'{W}start')}" if pn is not None else "无"
    brk = sp.find(f"{W}type")
    brk = brk.get(f"{W}val") if brk is not None else "默认(下一页)"
    print(f"节{n}: #{i} 标记段文本='{t[:25]}' pgNumType[{pn}] 分节={brk} 含[{','.join(kids)}]")
    if n <= len(marks):
        print(f"     该节起始于: {[x for x in texts[max(0,i-60):i] if x][-1][:40]!r} ... (往前推60段)")
