"""③ 汇总 A13/A14/A15 在 toMax 上的 pearson_r（两个 sheet：01Preference / 10 属性平均）。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"

CODE = r'''
import glob, os
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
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
    v = m.get("pearson_r")
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if not np.isfinite(v) else v

rows_overall, rows_attr, rows_n = {}, {}, {}
for tag, exp in EXPS:
    for race in RACES:
        x = f"{BASE}/{exp}/predict_p_{race}/results/test_results.xlsx"
        if not os.path.isfile(x):
            rows_overall.setdefault(race, {})[tag] = None
            rows_attr.setdefault(race, {})[tag] = None
            rows_n.setdefault(race, {})[tag] = 0
            continue
        o = pearson_of(x, "Overall_01Preference")
        rows_overall.setdefault(race, {})[tag] = o
        vals = []
        for sh in pd.ExcelFile(x).sheet_names:
            if sh.startswith("Overall_") and sh != "Overall_01Preference":
                v = pearson_of(x, sh)
                if v is not None:
                    vals.append(v)
        rows_attr.setdefault(race, {})[tag] = float(np.mean(vals)) if vals else None
        rows_n.setdefault(race, {})[tag] = len(vals)

def write_sheet(wb, title, data, fmt="0.0000"):
    ws = wb.create_sheet(title)
    tags = [t for t, _ in EXPS]
    ws.append(["dskin_nation"] + tags)
    for c in range(1, len(tags) + 2):
        cell = ws.cell(row=1, column=c)
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = PatternFill("solid", start_color="4472C4")
        cell.alignment = Alignment(horizontal="center")
    for race in RACES:
        ws.append([race] + [data.get(race, {}).get(t) for t in tags])
    # 四族裔均值（只对有值的求）
    ws.append(["MEAN"] + [
        (np.nanmean([data[r][t] for r in RACES if data.get(r, {}).get(t) is not None])
         if any(data.get(r, {}).get(t) is not None for r in RACES) else None) for t in tags])
    for r in range(2, ws.max_row + 1):
        for c in range(2, len(tags) + 2):
            cell = ws.cell(row=r, column=c)
            cell.number_format = fmt
            cell.alignment = Alignment(horizontal="center")
    for r in range(ws.max_row, ws.max_row + 1):
        for c in range(1, len(tags) + 2):
            ws.cell(row=r, column=c).font = Font(bold=True)
    ws.column_dimensions["A"].width = 16
    for c in range(2, len(tags) + 2):
        ws.column_dimensions[get_column_letter(c)].width = 12

wb = Workbook()
wb.remove(wb.active)
write_sheet(wb, "Overall_01Preference", rows_overall)
write_sheet(wb, "Attr10_mean", rows_attr)
write_sheet(wb, "Attr10_n_valid", rows_n, fmt="0")

# 同时打印一份到 stdout
for name, data in [("Overall_01Preference", rows_overall), ("Attr10_mean", rows_attr),
                   ("Attr10_n_valid", rows_n)]:
    print(f"\n=== {name} ===")
    print(pd.DataFrame(data).reindex(RACES).to_string(float_format=lambda v: f"{v:.4f}"))

out = "/root/autodl-tmp/deepskin/predict_p/output_cfd/_summary/A13_A15_tomax_pearson.xlsx"
os.makedirs(os.path.dirname(out), exist_ok=True)
wb.save(out)
print("\nwrote", out)
'''

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\cfd\_sum_tomax.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\cfd\_sum_tomax.py", "/root/autodl-tmp/_sum_tomax.py")
sftp.close()

cmd = ("echo '--- 补跑进度 ---'; tail -6 /root/autodl-tmp/tomax_missing.log; "
       "echo '--- 汇总 ---'; cd /root/autodl-tmp/deepskin && "
       "/root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_sum_tomax.py 2>&1 | tail -30")
i, o, e = cli.exec_command(cmd, timeout=600)
print(o.read().decode("utf-8", "replace"))

# 取回本地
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
