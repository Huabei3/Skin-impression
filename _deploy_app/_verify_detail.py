# -*- coding: utf-8 -*-
"""逐值核对: 云上 smoke f01i vs MATLAB verify_app_test_out.xlsx f01i。"""
import pandas as pd
import numpy as np

SMOKE = r"d:\work\VIVOSkinExpe\deepskin\_deploy_app\_smoke_download.xlsx"
MATLAB = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\verify_app_test_out.xlsx"

smk = pd.read_excel(SMOKE, sheet_name="f01i")
mat = pd.read_excel(MATLAB, sheet_name="f01i")

print("=== smoke f01i ===")
print(smk.to_string())
print("\ncolumns:", list(smk.columns))
print("dtypes:", smk.dtypes.to_dict())
print("\n=== MATLAB f01i ===")
print(mat.to_string())
print("dtypes:", mat.dtypes.to_dict())

# 按 file_name 对齐并对比
mat = mat.set_index("file_name").sort_index()
smk = smk.set_index("file_name").sort_index()
print("\n=== 逐列对比 (max abs diff) ===")
cols = [c for c in mat.columns if c not in ("group", "subject", "stimulus")]
all_ok = True
for c in cols:
    if c not in smk.columns:
        print(f"  {c}: MISSING in smoke"); all_ok = False; continue
    a = pd.to_numeric(mat[c], errors="coerce").to_numpy(dtype=float)
    b = pd.to_numeric(smk[c], errors="coerce").to_numpy(dtype=float)
    if len(a) != len(b):
        print(f"  {c}: LEN mismatch {len(a)} vs {len(b)}"); all_ok = False; continue
    diff = np.abs(a - b)
    m = diff.max()
    tol = 1e-4
    ok = bool(np.all(np.isfinite(diff)) and m <= tol)
    if not ok:
        all_ok = False
    print(f"  {c:>14s}: max_diff={m:.2e}  {'OK' if ok else '!!! MISMATCH !!!'}")
print("\n=== 结论:", "全部一致 ✅" if all_ok else "存在不一致 ❌", "===")
