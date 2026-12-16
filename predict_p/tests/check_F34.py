"""F34 判别实验：untrained head 在导出 xlsx 时必须写 N/A，而不是随机权重算出的指标。

审计报告指出 F30 只验证了 untrained_heads 列表本身，没有验证"出表时那几列不是随机值"。
本实验直接调用 export_to_xlsx 生成真实 xlsx，再读回断言。

判据：
  1. 导出成功，且 untrained 的 attr 有 Overall_{attr} sheet
  2. 该 sheet 的 pearson_r 单元格文本是 "N/A"（不是数字）
  3. 非 untrained 的 attr 仍然是数字
  4. PerGroup of untrained attr 只有表头（无数据行）
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

import openpyxl  # noqa: E402

from predict_p.test_only import export_to_xlsx  # noqa: E402
from predict_p.test_only import ALL_ATTRIBUTES  # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


print("=" * 60)
print("F34")
print("=" * 60)

# export_to_xlsx 内部固定用 ALL_ATTRIBUTES 遍历列，所以 predictions 必须有 10 列
attrs = list(ALL_ATTRIBUTES)
DEAD = "02Attractiveness"
N = 20
rng = np.random.default_rng(0)

preds = rng.uniform(0, 1, size=(N, len(attrs))).astype(np.float32)
meta = [{"original_name": f"img{i:03d}", "scene_person": "f01i", "i_or_r": "i"} for i in range(N)]
result = {"predictions": preds, "metadata": meta}

per_attr_gt = {m["original_name"]: {a: float(rng.uniform(0, 1)) for a in attrs} for m in meta}

args = argparse.Namespace(multi_head=True, model_variant="v3", race="CA", exp_name="F34test")

tmpdir = Path(tempfile.mkdtemp())
out = tmpdir / "test_results.xlsx"

print("[1] 导出（untrained_heads=['02Attractiveness']）")
try:
    export_to_xlsx(str(out), args, result, per_attr_gt, None,
                   untrained_heads=["02Attractiveness"])
    check("export succeeded", out.exists(), str(out))
except Exception as e:  # noqa: BLE001
    check("export succeeded", False, f"{type(e).__name__}: {e}")

if not out.exists():
    print("\nRESULT: FAIL")
    sys.exit(1)

wb = openpyxl.load_workbook(out)
print("    sheets:", wb.sheetnames[:8], "...")

# ---- 2. untrained attr -> N/A ----
print("[2] Overall_02Attractiveness 的 pearson_r 必须是 N/A")
sh = "Overall_02Attractiveness"
if sh in wb.sheetnames:
    ws = wb[sh]
    val = None
    for r in range(2, ws.max_row + 1):
        if str(ws.cell(row=r, column=1).value).strip() == "pearson_r":
            val = ws.cell(row=r, column=2).value
            break
    check("pearson_r cell == 'N/A'", str(val) == "N/A", f"got {val!r}")
else:
    check(f"sheet {sh} exists", False)

# ---- 3. 正常 attr 仍是数字 ----
print("[3] Overall_01Preference 的 pearson_r 必须是数字")
sh2 = "Overall_01Preference"
if sh2 in wb.sheetnames:
    ws = wb[sh2]
    val2 = None
    for r in range(2, ws.max_row + 1):
        if str(ws.cell(row=r, column=1).value).strip() == "pearson_r":
            val2 = ws.cell(row=r, column=2).value
            break
    check("pearson_r is a number", isinstance(val2, (int, float)), f"got {val2!r}")
else:
    check(f"sheet {sh2} exists", False)

# ---- 4. untrained attr 的 PerGroup 无数据行 ----
print("[4] PerGroup_02Attractiveness 只有表头")
shp = "PerGroup_02Attractiveness"
if shp in wb.sheetnames:
    ws = wb[shp]
    # 表头 1 行；有数据时 max_row > 1
    check("PerGroup has no data rows", ws.max_row == 1, f"max_row={ws.max_row}")
else:
    check(f"sheet {shp} exists", False)

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
sys.exit(0 if not FAIL else 1)
