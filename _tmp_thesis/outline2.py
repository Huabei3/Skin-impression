# -*- coding: utf-8 -*-
"""按 outlineLvl / 文本正则 识别章节标题"""
import os, re, zipfile, collections
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OUT = os.path.dirname(os.path.abspath(__file__))
f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"

styles = collections.Counter()
paras = []
with zipfile.ZipFile(f3) as z:
    root = ET.parse(z.open("word/document.xml")).getroot()
    body = root.find(f"{W}body")
    idx = 0
    for el in body:
        tag = el.tag.split("}")[1]
        if tag == "p":
            txt = "".join(n.text or "" for n in el.findall(f".//{W}t")).strip()
            ppr = el.find(f"{W}pPr")
            style, lvl = "", None
            if ppr is not None:
                ps = ppr.find(f"{W}pStyle")
                if ps is not None:
                    style = ps.get(f"{W}val", "")
                ol = ppr.find(f"{W}outlineLvl")
                if ol is not None:
                    lvl = ol.get(f"{W}val")
            styles[style] += 1
            paras.append((idx, style, lvl, txt))
            idx += 1
        elif tag == "tbl":
            paras.append((idx, "TABLE", None, "【表格】"))
            idx += 1

RE = re.compile(r"^(\d+(\.\d+){0,3})\s+\S")
CH = re.compile(r"^第[一二三四五六七八九十]+章")
out = []
for i, style, lvl, txt in paras:
    if not txt:
        continue
    is_h = (lvl is not None) or bool(RE.match(txt)) or bool(CH.match(txt))
    if is_h and len(txt) < 60:
        out.append(f"[{i}] lvl={lvl} style={style} | {txt}")

with open(os.path.join(OUT, "04_论文大纲.txt"), "w", encoding="utf-8") as f:
    f.write(f"=== 样式统计 ===\n{styles.most_common(20)}\n\n=== 标题 ===\n")
    f.write("\n".join(out))
print(f"标题数 {len(out)} / 段落总数 {len(paras)}")
print(styles.most_common(15))
