# -*- coding: utf-8 -*-
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import docx

path = r"D:\work\VIVOSkinExpe\thesis\paper\复杂条件下的肤色主观喜好与感知印象研究.docx"
out = r"d:\work\VIVOSkinExpe\deepskin\_transcribe_peggy\paper_full.txt"

d = docx.Document(path)
buf = []
buf.append(f"PARAGRAPHS={len(d.paragraphs)} TABLES={len(d.tables)}")
for i, p in enumerate(d.paragraphs):
    t = p.text.strip()
    if t:
        buf.append(f"[P{i}] {t}")
for ti, t in enumerate(d.tables):
    buf.append(f"\n=====TABLE {ti} ({len(t.rows)}x{len(t.columns)})=====")
    for r in t.rows:
        cells = [c.text.strip() for c in r.cells]
        if any(cells):
            buf.append(" | ".join(cells))

with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(buf))
print("OK paras", len(d.paragraphs), "tables", len(d.tables))
