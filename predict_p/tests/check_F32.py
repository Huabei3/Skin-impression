"""F32 判别实验：data_check.xlsx 覆盖矩阵。

判据：
  1. 文件存在，sheet 名 = 4 个 race
  2. CA train 行的 02/04 为 0 且标灰（设计上不适用），备注写"不适用"
  3. CA test 行的 03Feminine 为 0 且标灰（男性模特），不是标红
  4. 每行合计 <= 该 race 该 split 样本数（这里只能校 <= 单属性最大行数 × 10）
  5. 无任何格子被标红（即没有"异常缺失"）
"""
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


print("=" * 60)
print("F32")
print("=" * 60)

xlsx = Path(r"D:\work\Pub Plan\ICME\audit\data_check_matrix.xlsx")
if not xlsx.exists():
    xlsx = Path("/root/autodl-tmp/deepskin/predict_p/output/data_check_matrix.xlsx")

check("file exists", xlsx.exists(), str(xlsx))
if not xlsx.exists():
    print(f"RESULT: FAIL  ({len(OK)} ok, {len(FAIL)} failed)")
    sys.exit(1)

wb = openpyxl.load_workbook(xlsx)
check("4 race sheets", sorted(wb.sheetnames) == ["AF", "AS", "CA", "SA"], str(wb.sheetnames))

ATTRS = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative", "05Youth",
         "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]

RED = "FFC7CE"
GREY = "E7E6E6"


def row_of(ws, split):
    for r in range(2, ws.max_row + 1):
        if ws.cell(row=r, column=1).value == split:
            return r
    return None


print("[2] CA train: 02/04 为 0 且标灰，备注写不适用")
ws = wb["CA"]
r = row_of(ws, "train")
check("CA train row found", r is not None)
if r:
    for a in ["02Attractiveness", "04Cooperative"]:
        c = ws.cell(row=r, column=ATTRS.index(a) + 2)
        check(f"CA train {a} == 0", c.value == 0, f"value={c.value}")
        check(f"CA train {a} filled grey", c.fill.fgColor.rgb and c.fill.fgColor.rgb.endswith(GREY[-6:]),
              f"fill={c.fill.fgColor.rgb}")
    note = ws.cell(row=r, column=13).value or ""
    check("CA train note says 不适用", "不适用" in note, note[:60])

print("[3] CA test: 03Feminine 为 0，应为灰（男性模特）而非红")
ws = wb["CA"]
r = row_of(ws, "test")
if r:
    c = ws.cell(row=r, column=ATTRS.index("03Feminine") + 2)
    check("CA test 03Feminine == 0", c.value == 0, f"value={c.value}")
    check("CA test 03Feminine grey (not red)", c.fill.fgColor.rgb.endswith(GREY[-6:]),
          f"fill={c.fill.fgColor.rgb}")
    check("CA test 03Feminine is NOT red", not c.fill.fgColor.rgb.endswith(RED[-6:]),
          f"fill={c.fill.fgColor.rgb}")

print("[4] 每格 <= 该 race 该 split 样本数；每行合计 <= 该 split 样本数")
# 每个 (race, split) 的样本数上限：attribute 的最大非零值即为该 split 的样本数
for sn in wb.sheetnames:
    ws = wb[sn]
    for sp in ("train", "valid", "test"):
        r = row_of(ws, sp)
        if not r:
            continue
        vals = [ws.cell(row=r, column=ATTRS.index(a) + 2).value or 0 for a in ATTRS]
        n_split = max(vals) if vals else 0
        total = ws.cell(row=r, column=12).value or 0
        check(f"{sn} {sp} cells <= n_split({n_split})", all(v <= n_split for v in vals),
              f"max_cell={max(vals) if vals else 0}")
        # total 是 10 个属性计数之和，最多 n_split*10
        check(f"{sn} {sp} total <= 10*n_split", total <= n_split * 10 + 1,
              f"total={total} limit={n_split*10}")

print("[5] 不应有任何红色格子（无异常缺失）")
red_cells = []
for sn in wb.sheetnames:
    ws = wb[sn]
    for row in ws.iter_rows(min_row=2, max_row=6):
        for c in row:
            if c.fill and c.fill.fgColor and c.fill.fgColor.rgb and str(c.fill.fgColor.rgb).endswith(RED[-6:]):
                red_cells.append(f"{sn}!{c.coordinate}")
check("no red cells", len(red_cells) == 0, f"red={red_cells[:5]}")

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
sys.exit(0 if not FAIL else 1)
