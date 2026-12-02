# -*- coding: utf-8 -*-
"""定位各节边界、页眉页脚引用与页脚内容"""
import os, re, zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
OUT = os.path.dirname(os.path.abspath(__file__))
f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"

z = zipfile.ZipFile(f3)
root = ET.parse(z.open("word/document.xml")).getroot()
body = root.find(f"{W}body")

# 段落级：找 sectPr（段内 sectPr 表示该段结束后分节）
cur_last = ""
sec_idx = 0
secs = []
for el in body:
    tag = el.tag.split("}")[1]
    if tag == "p":
        txt = "".join(n.text or "" for n in el.findall(f".//{W}t")).strip()
        if txt:
            cur_last = txt
        ppr = el.find(f"{W}pPr")
        if ppr is not None:
            sp = ppr.find(f"{W}sectPr")
            if sp is not None:
                sec_idx += 1
                secs.append((sec_idx, "段落末分节", cur_last[:45], sp))
    elif tag == "tbl":
        pass
# 文档末 sectPr
last = body.find(f"{W}sectPr")
if last is not None:
    sec_idx += 1
    secs.append((sec_idx, "文档末尾分节", cur_last[:45], last))

print(f"=== 共 {len(secs)} 节 ===")
rels = ET.parse(z.open("word/_rels/document.xml.rels")).getroot()
relmap = {r.get("Id"): r.get("Target") for r in rels}
for i, kind, lasttxt, sp in secs:
    info = []
    pn = sp.find(f"{W}pgNumType")
    if pn is not None:
        info.append(f"fmt={pn.get(f'{W}fmt')} start={pn.get(f'{W}start')}")
    for tag in ("headerReference", "footerReference"):
        for h in sp.findall(f"{W}{tag}"):
            t = relmap.get(h.get(f"{R}id"), "?")
            info.append(f"{tag.replace('Reference','')}={t}({h.get(f'{W}type')})")
    print(f"节{i} [{kind}] 上节末内容: {lasttxt}")
    print(f"    {'; '.join(info)}")

# 页脚内容
print("\n=== 页脚内容 ===")
for f in ["word/footer1.xml","word/footer2.xml","word/footer3.xml","word/footer4.xml",
          "word/footer5.xml","word/footer6.xml","word/footer7.xml"]:
    try:
        x = z.open(f).read().decode("utf-8")
    except KeyError:
        continue
    has_page = "PAGE" in x
    t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x))
    print(f"{f}: PAGE域={has_page} 文本='{t}'")
