# -*- coding: utf-8 -*-
"""提取答辩意见 / 修改后申请答辩表 / 论文全文"""
import os, sys, zipfile, io
import xml.etree.ElementTree as ET

OUT = os.path.dirname(os.path.abspath(__file__))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NS = {"w": W[1:-1]}

def docx_text(path):
    """提取 docx 正文，保留段落换行与表格结构"""
    lines = []
    with zipfile.ZipFile(path) as z:
        tree = ET.parse(z.open("word/document.xml"))
        root = tree.getroot()
        body = root.find(f"{{{NS['w']}}}body")
        for el in body:
            tag = el.tag.split("}")[1]
            if tag == "p":
                t = "".join(n.text or "" for n in el.findall(f".//{{{NS['w']}}}t"))
                if t.strip():
                    lines.append(t.strip())
            elif tag == "tbl":
                lines.append("【表格开始】")
                for tr in el.findall(f"{{{NS['w']}}}tr"):
                    cells = []
                    for tc in tr.findall(f"{{{NS['w']}}}tc"):
                        ct = " ".join(
                            "".join(n.text or "" for n in p.findall(f".//{{{NS['w']}}}t"))
                            for p in tc.findall(f"{{{NS['w']}}}p")
                        ).strip()
                        cells.append(ct)
                    lines.append(" | ".join(cells))
                lines.append("【表格结束】")
    return "\n".join(lines)

def docx_comments(path):
    out = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "word/comments.xml" in names:
            root = ET.parse(z.open("word/comments.xml")).getroot()
            for c in root.findall(f"{{{NS['w']}}}comment"):
                cid = c.get(f"{{{NS['w']}}}id")
                au = c.get(f"{{{NS['w']}}}author")
                txt = "".join(n.text or "" for n in c.findall(f".//{{{NS['w']}}}t"))
                out.append(f"[批注{cid} by {au}] {txt}")
        # 修订
        root = ET.parse(z.open("word/document.xml")).getroot()
        ins = len(root.findall(f".//{{{NS['w']}}}ins"))
        dele = len(root.findall(f".//{{{NS['w']}}}del"))
    return "\n".join(out), ins, dele

def write(name, content):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"{name}: {len(content)} chars")
    return p

# ---- 1. 答辩专家意见 ----
f1 = r"D:\work\VIVOSkinExpe\thesis\documents\秦 答辩意见修改.docx"
txt1 = docx_text(f1)
cmt1, ins1, del1 = docx_comments(f1)
write("01_答辩意见修改_正文.txt", txt1)
write("01_答辩意见修改_批注.txt", f"修订：{ins1} 处插入, {del1} 处删除\n\n{cmt1}")

# ---- 2. 修改后申请答辩表 (pdf 优先) ----
f2 = r"D:\work\VIVOSkinExpe\thesis\paper\模板文件\秦蓓嘉 修改后申请答辩表.pdf"
import fitz
doc = fitz.open(f2)
pages = []
for i, pg in enumerate(doc):
    pages.append(f"\n===== 第{i+1}页 =====\n" + pg.get_text())
write("02_修改后申请答辩表.txt", "".join(pages))

# ---- 3. 论文全文 ----
f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"
txt3 = docx_text(f3)
write("03_论文全文_9.16答辩后.txt", txt3)
cmt3, ins3, del3 = docx_comments(f3)
write("03_论文_批注与修订.txt", f"修订：{ins3} 处插入, {del3} 处删除\n\n{cmt3}")
