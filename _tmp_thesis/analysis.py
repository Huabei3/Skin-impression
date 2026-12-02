# -*- coding: utf-8 -*-
"""检查文档节结构、页码域、图表题注与引用数量"""
import os, re, zipfile, collections
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OUT = os.path.dirname(os.path.abspath(__file__))
f3 = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究9.16答辩后.docx"

with zipfile.ZipFile(f3) as z:
    xml = z.open("word/document.xml").read().decode("utf-8")
    names = z.namelist()

print("=== 节(sectPr)统计 ===")
secs = re.findall(r"<w:sectPr[ >].*?</w:sectPr>|<w:sectPr[^>]*/>", xml, re.DOTALL)
print(f"节数: {len(secs)}")
for i, s in enumerate(secs, 1):
    st = re.search(r'<w:pgNumType([^/>]*)', s)
    tp = "titlePg" if "<w:titlePg" in s else ""
    print(f"  节{i}: pgNumType={st.group(1).strip() if st else '无'} {tp}")

print("\n=== 页码/引用域统计 ===")
print("PAGE 域:", xml.count("PAGE \\"))
print("PAGEREF 域:", xml.count("PAGEREF"))
print("SEQ 域:", xml.count(" SEQ "))
print("TOC 域:", xml.count("TOC \\"))
print("REF 域:", xml.count(" REF "))

print("\n=== 图片数量 ===")
print("drawing 内嵌图:", xml.count("<w:drawing>"))
print("pict 图:", xml.count("<w:pict>"))

print("\n=== 目录/页眉页脚文件 ===")
print([n for n in names if "header" in n or "footer" in n])

# 图表题注
txt = open(os.path.join(OUT, "03_论文全文_9.16答辩后.txt"), encoding="utf-8").read()
cap_fig = re.findall(r"^图\s*(\d+\.\d+)\s", txt, re.M)
cap_tab = re.findall(r"^表\s*(\d+\.\d+)\s", txt, re.M)
print(f"\n图题注 {len(cap_fig)} 个, 表题注 {len(cap_tab)} 个")
dup_f = [k for k, v in collections.Counter(cap_fig).items() if v > 1]
dup_t = [k for k, v in collections.Counter(cap_tab).items() if v > 1]
print("重复图号:", dup_f)
print("重复表号:", dup_t)

# 正文引用图/表
ref_fig = re.findall(r"图\s*(\d+\.\d+)", txt)
ref_tab = re.findall(r"表\s*(\d+\.\d+)", txt)
print(f"全文出现 图X.Y 次数 {len(ref_fig)}, 表X.Y 次数 {len(ref_tab)}")
