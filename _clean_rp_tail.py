# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding='utf-8')

PATH = r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\RP_draft_agentic_isp_tuning.md"

with open(PATH, "r", encoding="utf-8") as f:
    lines = f.readlines()

print("Total lines:", len(lines))

# 找到 6.10 结束行（"人类信任" 那行之后就是结尾残留）
keep_end = None
for i, ln in enumerate(lines):
    if ln.startswith("*Section 6 added 2026-08-28 (WP walkthrough & FAQ). Sections 6.8"):
        keep_end = i
        print("Anchor line index:", i, repr(ln))

if keep_end is None:
    print("ANCHOR NOT FOUND - abort")
    sys.exit(1)

# 保留 anchor 行及其之前的所有内容，删除之后所有行
new_content = "".join(lines[: keep_end + 1])

# 确保以单个换行结尾
new_content = new_content.rstrip("\n") + "\n"

with open(PATH, "w", encoding="utf-8") as f:
    f.write(new_content)

print("Truncated. New line count:", new_content.count("\n") + 1)
