# -*- coding: utf-8 -*-
"""逐级对比 MATLAB vs Python 渲染中间变量，定位 3 个差异像素首次出现的环节。"""
import numpy as np
import scipy.io as sio

MAT = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered\phase2\i\f01i"
PY = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered_python\phase2\i\f01i"

stem = "H3K_01[59.0378,23.8328,43.1617]"

def load(path):
    d = sio.loadmat(path)
    d.pop("__header__", None); d.pop("__version__", None); d.pop("__globals__", None)
    return d

mt_dlab = load(f"{MAT}\\{stem}_delta_lab.mat")
py_dlab = load(f"{PY}\\{stem}_delta_lab.mat")
mt_lab2 = load(f"{MAT}\\{stem}_lab2.mat")
py_lab2 = load(f"{PY}\\{stem}_lab2.mat")
mt_xyz2 = load(f"{MAT}\\{stem}.mat")
py_xyz2 = load(f"{PY}\\{stem}.mat")
mt_out = load(f"{MAT}\\{stem}_outnew.mat")
py_out = load(f"{PY}\\{stem}_outnew.mat")

def show(name, d):
    print(f"  {name}: keys={list(d.keys())}")
    for k, v in d.items():
        print(f"    {k}: shape={v.shape} dtype={v.dtype}")

print("=" * 72)
print("[变量名与形状]")
show("MATLAB delta_lab", mt_dlab); show("Python delta_lab", py_dlab)
show("MATLAB lab2", mt_lab2); show("Python lab2", py_lab2)
show("MATLAB xyz2", mt_xyz2); show("Python xyz2", py_xyz2)
show("MATLAB outnew", mt_out); show("Python outnew", py_out)

# 取变量
dlab_m = mt_dlab["delta_lab"]; dlab_p = py_dlab["delta_lab"]
lab2_m = mt_lab2["lab2_img"]; lab2_p = py_lab2["lab2_img"]
xyz2_m = mt_xyz2["xyz2_img"]; xyz2_p = py_xyz2["xyz2_img"]
out_m = mt_out["outnew_img"]; out_p = py_out["outnew_img"]

print()
print("=" * 72)
print("① delta_lab（1x3）")
print(f"  MATLAB = {dlab_m.ravel()}")
print(f"  Python = {dlab_p.ravel()}")
print(f"  diff    = {np.abs(dlab_m - dlab_p).ravel()}")

pixels = [(40,171),(44,215),(93,259)]

def cmp_stage(name, A, B, scale=255.0):
    print()
    print("=" * 72)
    print(f"② {name}   shape={A.shape}")
    d = np.abs(A - B)
    print(f"  全局 max_abs_diff = {d.max():.6g}   mean = {d.mean():.6g}")
    nz = np.where(d.reshape(-1, d.shape[-1]).max(axis=1) > 1e-9)[0]
    print(f"  非零差异像素数 = {len(nz)}")
    for (r, c) in pixels:
        print(f"  ({r},{c})  MT={A[r,c]}  PY={B[r,c]}  |diff|={d[r,c]}  maxdiff={d[r,c].max():.6g}")
    # 差异最大的前 5 个像素
    flat = d.reshape(-1, d.shape[-1]).max(axis=1)
    top = np.argsort(flat)[::-1][:5]
    h, w = A.shape[0], A.shape[1]
    print("  top5 差异像素:")
    for idx in top:
        r, c = divmod(int(idx), w)
        print(f"    ({r},{c}) maxdiff={flat[idx]:.6g}  MT={A[r,c]}  PY={B[r,c]}")

cmp_stage("lab2_img（应用 delta 后 Lab）", lab2_m, lab2_p)
cmp_stage("xyz2_img（LUT 输入 XYZ）", xyz2_m, xyz2_p)
cmp_stage("outnew_img（LUT 输出 RGB 0~1）", out_m, out_p, 255.0)
