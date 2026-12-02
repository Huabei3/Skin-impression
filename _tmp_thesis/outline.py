# -*- coding: utf-8 -*-
"""提取论文大纲（标题层级 + 段落序号），并输出各章节行号索引"""
import os, zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OUT = os.path.dirname(os.path.abspath(__file__))

def iter_body(path):
    with zipfile.ZipFile(path) as z:
        root = ET.parse(z.open("word/document.xml")).getroot()
        body = root.find(f"{W}body")
        idx = 0
        for el in body:
            tag = el.tag.split("}")[1]
            if tag == "p":
                txt = "".join(n.text or "" for n in el.findall(f".//{W}t"))
                style = ""
                ppr = el.find(f"{W}pPr")
                if ppr is not None:
                    ps = ppr.find(f"{W}pStyle")
                    if ps is not None:
                        style = ps.get(f"{W}val", "")
                yield idx, style, txt
                idx += 1
            elif tag == "tbl":
                yield idx, "TABLE", "【表格】"
                idx += 1

f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"
rows = []
for i, style, txt in iter_body(f3):
    s = style.lower()
    if "heading" in s or "标题" in s or s.startswith("h"):
        rows.append(f"[{i}] <{style}> {txt.strip()}")
    elif txt.strip() in ("摘要", "ABSTRACT", "Abstract", "目录", "参考文献", "致谢", "附录"):
        rows.append(f"[{i}] <{style}> {txt.strip()}")

with open(os.path.join(OUT, "04_论文大纲.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(rows))
print(f"共 {len(rows)} 个标题行")
print("\n".join(rows[:80]))
