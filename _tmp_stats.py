"""汇总下载到本地的 4 个 test_results.xlsx：pearson_r + 各属性 de00_ori / de00_target。"""
import glob
import os

import pandas as pd

BASE = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\beforelossmask_tomax"
rows_ov, rows_lab = [], []
for p in sorted(glob.glob(os.path.join(BASE, "predict_p_*", "results", "test_results.xlsx"))):
    race = p.split("predict_p_")[1].split(os.sep)[0]
    xl = pd.ExcelFile(p)
    o = pd.read_excel(xl, "Overall_01Preference")
    m = dict(zip(o.iloc[:, 0].astype(str).str.strip(), o.iloc[:, 1]))
    rows_ov.append({"race": race, "pearson_r": m.get("pearson_r"), "mae": m.get("mae")})
    for sh in xl.sheet_names:
        if not sh.startswith("RawData_"):
            continue
        attr = sh.replace("RawData_", "")
        d = pd.read_excel(xl, sh)
        rows_lab.append({"race": race, "attribute": attr,
                         "de00_ori": d["de00_ori"].mean(),
                         "de00_target": d["de00_target"].mean(),
                         "n": len(d)})

ov = pd.DataFrame(rows_ov)
lab = pd.DataFrame(rows_lab)
print("=== Overall_01Preference ===")
print(ov.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
print("\n=== 各属性 de00_ori / de00_target（4 race 平均）===")
print(lab.groupby("attribute")[["de00_ori", "de00_target"]].mean()
      .round(3).to_string())
