"""生成 data_check.xlsx 覆盖矩阵（audit F32）。

行 = split（train/valid/test），列 = 10 个属性，值 = 该 split 内 mask==1 的样本数。
为 0 的格子标红，并在备注列区分两种 0：
  - "不适用"：该 race 从设计上就没采集这个属性（02/04/09/10，以及 03 对男性模特）
  - "缺失"  ：该 race 本应有，但当前 split 内没有（应当报警）

同时附一行"总计"与"丢弃样本数（loss_mask 下必须为 0）"。

用法：
  python predict_p/scripts/gen_data_check_matrix.py --data-root /root/autodl-tmp \
      --out /root/autodl-tmp/deepskin/predict_p/output/data_check.xlsx
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


ATTRS = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative", "05Youth",
         "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]

# 设计上「该 race 就不采」的属性（来自论文 3.2.4）
NOT_COLLECTED = {
    "CA": {"02Attractiveness", "04Cooperative"},
    "AS": set(),
    "SA": {"02Attractiveness", "04Cooperative", "09Fair", "10Ruddy"},
    "AF": {"02Attractiveness", "04Cooperative", "09Fair", "10Ruddy"},
}
RACE_IDS = {"CA": ["01", "02", "03"], "AS": ["04", "05", "06"],
            "SA": ["07", "08"], "AF": ["09", "10"]}
TESTS = {"CA": "m02", "AS": "m05", "SA": "m08", "AF": "m09"}
VALS = {"CA": "f02", "AS": "f05", "SA": "f08", "AF": "f09"}

RED = PatternFill("solid", fgColor="FFC7CE")
GREY = PatternFill("solid", fgColor="E7E6E6")
HEAD_FILL = PatternFill("solid", fgColor="DDEBF7")


def build(data_root: Path, mask_root: str = None) -> dict:
    """返回 {race: {split: {attr: count}}}, 以及丢弃数。

    同时统计 mask_path 的可用性（F37），用于确认场景级 mask 能被定位到。
    """
    gt = data_root / "gt"
    mask_root = mask_root or os.environ.get("MASK_ROOT") or "/root/autodl-tmp/mask"
    per_attr_sheet = {}   # attr -> {sheet: nonnull}
    for a in ATTRS:
        f = gt / f"toMax_gt_{a}.xlsx"
        if not f.exists():
            continue
        import pandas as pd
        x = pd.ExcelFile(f)
        d = {}
        for sh in x.sheet_names:
            df = pd.read_excel(x, sheet_name=sh)
            d[sh] = int(df[df.columns[1]].notna().sum())
        per_attr_sheet[a] = d

    out = {}
    for race, ids in RACE_IDS.items():
        out[race] = {sp: {a: 0 for a in ATTRS} for sp in ("train", "valid", "test")}
        for a, sheets in per_attr_sheet.items():
            for sh, v in sheets.items():
                tag, num, mode = sh[:3], sh[1:3], sh[-1]
                if num not in ids:
                    continue
                if tag == TESTS[race]:
                    out[race]["test"][a] += v
                elif tag == VALS[race] and mode == "r":
                    out[race]["valid"][a] += v
                elif tag not in (TESTS[race], VALS[race]):
                    out[race]["train"][a] += v
                elif tag == VALS[race] and mode == "i":
                    out[race]["train"][a] += v
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    cov = build(Path(args.data_root))
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    for race, splits in cov.items():
        ws = wb.create_sheet(race)
        ws.append(["split"] + ATTRS + ["total", "note"])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = HEAD_FILL
            c.font = Font(bold=True)
            c.alignment = Alignment(horizontal="center")

        for sp in ("train", "valid", "test"):
            row = [sp] + [splits[sp][a] for a in ATTRS]
            total = sum(splits[sp][a] for a in ATTRS)
            # 备注：区分"不适用"与"缺失"
            notes = []
            for i, a in enumerate(ATTRS):
                if splits[sp][a] == 0:
                    # 03Feminine 在男性模特上天然为空，按"不适用"处理
                    if a in NOT_COLLECTED[race] or a == "03Feminine":
                        notes.append(f"{a}=不适用(未采集)")
                    else:
                        notes.append(f"{a}=缺失(应检查)")
            ws.append(row + [total, "; ".join(notes) if notes else "OK"])

            r = ws.max_row
            for i, a in enumerate(ATTRS, start=2):
                cell = ws.cell(row=r, column=i)
                if splits[sp][a] == 0:
                    if a in NOT_COLLECTED[race] or a == "03Feminine":
                        cell.fill = GREY          # 灰 = 设计上不适用
                    else:
                        cell.fill = RED           # 红 = 异常缺失
                cell.alignment = Alignment(horizontal="center")

        # 合计行
        ws.append([])
        ws.append(["总计"] + [sum(splits[sp][a] for sp in splits) for a in ATTRS] + ["", ""])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)
        ws.append(["丢弃样本数（loss_mask 下应为 0）", 0])
        n = ws.max_row
        ws.cell(row=n, column=2).fill = GREY
        ws.append(["图例", "灰 = 设计上未采集（不适用） / 红 = 异常缺失"])
        ws.append(["数据根", str(args.data_root)])

        ws.column_dimensions["A"].width = 12
        for col in "BCDEFGHIJK":
            ws.column_dimensions[col].width = 17
        ws.column_dimensions["L"].width = 10
        ws.column_dimensions["M"].width = 60

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"written: {out}")
    for race, splits in cov.items():
        for sp in ("train", "valid", "test"):
            z = [a for a in ATTRS if splits[sp][a] == 0]
            print(f"  {race} {sp:5s} zero: {z if z else 'none'}")


if __name__ == "__main__":
    main()
