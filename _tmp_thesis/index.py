# -*- coding: utf-8 -*-
"""生成全文行号索引：短行(标题候选) + 关键字命中"""
import os, re

OUT = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(OUT, "03_论文全文_9.16答辩后.txt")
lines = open(src, encoding="utf-8").read().split("\n")

# 1) 标题候选：短行
short = []
for i, l in enumerate(lines, 1):
    t = l.strip()
    if 0 < len(t) <= 40 and not re.search(r"[。，；：、（）\"”]$", t):
        short.append(f"{i}\t{t}")

# 2) 关键字命中
KW = ["心理物理学", "消融", "展望", "特征化", "特性化", "评价集", "观察者", "陌生人",
      "附录", "两个领域", "不如", "相关算法领域", "年龄", "校准", "时效性", "应用价值",
      "PCA", "主成分", "验证集", "测试集", "表5.8", "图5.6", "参数", "朱", "隐私"]
hits = []
for i, l in enumerate(lines, 1):
    for k in KW:
        if k in l:
            hits.append(f"{i}\t[{k}]\t{l.strip()[:70]}")
            break

with open(os.path.join(OUT, "05_索引_标题候选.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(short))
with open(os.path.join(OUT, "06_索引_关键字.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(hits))
print(f"总行数 {len(lines)}; 标题候选 {len(short)}; 关键字命中 {len(hits)}")
