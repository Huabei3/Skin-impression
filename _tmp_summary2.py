"""修正打印方向后的汇总（等测试跑完后执行）。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"

CODE = r'''
import glob, os
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = "/root/autodl-tmp/deepskin/predict_p/output"
EXPS = [("A13", "ablation_delta_lab_v3"),
        ("A14", "ablation_delta_l_only_v3"),
        ("A15", "ablation_lab_vec_v3")]
RACES = ["SA", "CA", "AS", "AF"]

def pearson_of(xlsx, sheet):
    try:
        df = pd.read_excel(xlsx, sheet_name=sheet)
    except Exception:
        return None
    m = dict(zip(df.iloc[:, 0].astype(str).str.strip(), df.iloc[:, 1]))
    try:
        v = float(m.get("pearson_r"))
    except (TypeError, ValueError):
        return None
    return None if not np.isfinite(v) else v

def fmt(v):
    return "  —  " if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.4f}"

overall = pd.DataFrame(index=RACES, columns=[t for t, _ in EXPS], dtype=float)
attrm   = pd.DataFrame(index=RACES, columns=[t for t, _ in EXPS], dtype=float)
attrn   = pd.DataFrame(index=RACES, columns=[t for t, _ in EXPS], dtype=float)

for tag, exp in EXPS:
    for race in RACES:
        x = f"{BASE}/{exp}/predict_p_{race}/results/test_results.xlsx"
        if not os.path.isfile(x):
            continue
        overall.loc[race, tag] = pearson_of(x, "Overall_01Preference")
        vals = [pearson_of(x, sh) for sh in pd.ExcelFile(x).sheet_names
                if sh.startswith("Overall_") and sh != "Overall_01Preference"]
        vals = [v for v in vals if v is not None]
        attrm.loc[race, tag] = float(np.mean(vals)) if vals else np.nan
        attrn.loc[race, tag] = len(vals)

print("=== Overall_01Preference: pearson_r ===")
print(overall.to_string(float_format=lambda v: f"{v:.4f}", na_rep="—"))
print("\n=== 10 个 Overall_* 的 pearson_r 平均（NaN 不计入） ===")
print(attrm.to_string(float_format=lambda v: f"{v:.4f}", na_rep="—"))
print("\n=== 有效属性数（参与平均的 sheet 数） ===")
print(attrn.to_string(float_format=lambda v: f"{v:.0f}", na_rep="—"))
print("\n=== 四族裔均值 ===")
print(overall.mean().to_string(float_format=lambda v: f"{v:.4f}"))
print(attrm.mean().to_string(float_format=lambda v: f"{v:.4f}"))

wb = Workbook(); wb.remove(wb.active)

def write_sheet(title, df, numfmt):
    ws = wb.create_sheet(title)
    ws.append(["dskin_nation"] + list(df.columns))
    for c in range(1, len(df.columns) + 2):
        cell = ws.cell(row=1, column=c)
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = PatternFill("solid", start_color="4472C4")
        cell.alignment = Alignment(horizontal="center")
    for race in RACES:
        row = [race] + [df.loc[race, c] for c in df.columns]
        ws.append(row)
        r = ws.max_row
        for ci in range(2, len(df.columns) + 2):
            cell = ws.cell(row=r, column=ci)
            cell.number_format = numfmt
            cell.alignment = Alignment(horizontal="center")
            if df.iloc[r - 2, ci - 2] is None or (isinstance(df.iloc[r - 2, ci - 2], float)
                                                  and not np.isfinite(df.iloc[r - 2, ci - 2])):
                cell.value = None
    ws.append(["MEAN"] + [df[c].mean() for c in df.columns])
    r = ws.max_row
    for ci in range(1, len(df.columns) + 2):
        cell = ws.cell(row=r, column=ci)
        cell.font = Font(bold=True)
        if ci > 1:
            cell.number_format = numfmt
            cell.alignment = Alignment(horizontal="center")
    ws.column_dimensions["A"].width = 16
    for ci in range(2, len(df.columns) + 2):
        ws.column_dimensions[get_column_letter(ci)].width = 12

write_sheet("Overall_01Preference", overall, "0.0000")
write_sheet("Attr10_mean", attrm, "0.0000")
write_sheet("Attr10_n_valid", attrn, "0")

out = "/root/autodl-tmp/deepskin/predict_p/output_cfd/_summary/A13_A15_tomax_pearson.xlsx"
os.makedirs(os.path.dirname(out), exist_ok=True)
wb.save(out)
print("\nwrote", out)
'''

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\cfd\_sum2.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\cfd\_sum2.py", "/root/autodl-tmp/_sum2.py")
sftp.close()

cmd = ("echo '--- 补跑进度 ---'; tail -4 /root/autodl-tmp/tomax_missing.log; echo; "
       "cd /root/autodl-tmp/deepskin && /root/miniconda3/envs/deepskin/bin/python "
       "/root/autodl-tmp/_sum2.py 2>&1 | tail -40")
i, o, e = cli.exec_command(cmd, timeout=600)
print(o.read().decode("utf-8", "replace"))

local = r"D:\work\VIVOSkinExpe\deepskin\_summaries\A13_A15_tomax_pearson.xlsx"
os.makedirs(os.path.dirname(local), exist_ok=True)
sftp = cli.open_sftp()
try:
    sftp.get("/root/autodl-tmp/deepskin/predict_p/output_cfd/_summary/A13_A15_tomax_pearson.xlsx", local)
    print("fetched ->", local)
except Exception as ex:
    print("fetch failed:", ex)
sftp.close()
cli.close()
