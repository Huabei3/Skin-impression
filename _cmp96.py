# -*- coding: utf-8 -*-
"""对比 MATLAB vs Python 的 96 色 LUT 输出，并验证 max(abs(Lab)) vs max(Lab) 是否触发。"""
import sys
import numpy as np
import scipy.io as sio

BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
MAT = BASE + r"\I_render_stimuli"
PY = BASE + r"\I_render_stimuli_python"

# ---- 读数据 ----
mt_rgb = sio.loadmat(MAT + r"\test96_RGB.mat")["RGB"]          # MATLAB 基准
py_fast = sio.loadmat(PY + r"\test96_RGB_fast.mat")["RGB"]     # Python fast
py_ml = sio.loadmat(PY + r"\test96_RGB_matlab.mat")["RGB"]     # Python matlab 语义
XYZ10 = sio.loadmat(PY + r"\test96_XYZ10.mat")["XYZ10"]        # 96x3
lut = sio.loadmat(BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat")
XYZw = np.asarray(lut["XYZw"], dtype=np.float64)

# ---- xyz2lab（与 color_utils 同语义，独立复刻避免依赖）----
def xyz2lab(xyz, white):
    xyz = np.asarray(xyz, np.float64) / np.asarray(white, np.float64)
    thr = (6.0 / 29.0) ** 3
    f = np.where(xyz > thr, np.cbrt(xyz), (841.0 / 108.0) * xyz + 4.0 / 29.0)
    L = 116.0 * f[:, 1] - 16.0
    a = 500.0 * (f[:, 0] - f[:, 1])
    b = 200.0 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b], axis=1)

Lab = xyz2lab(XYZ10, XYZw)

print("=" * 70)
print("① max(max(Lab)) vs max(abs(Lab)) —— 96 色是否触发 bug")
print(f"   max(Lab)      = {Lab.max():.6f}")
print(f"   max(abs(Lab)) = {np.abs(Lab).max():.6f}")
print(f"   两者是否相等   = {np.isclose(Lab.max(), np.abs(Lab).max())}")
print(f"   tol_scalar 差异倍数 = {np.abs(Lab).max() / Lab.max():.6f}")
print(f"   Lab 最小值（L/a/b） = {Lab.min(axis=0)}")
print(f"   Lab 最大值（L/a/b） = {Lab.max(axis=0)}")

print()
print("=" * 70)
print("② MATLAB vs Python(matlab 语义) RGB 差异")
d_ml = np.abs(mt_rgb - py_ml)
print(f"   max_abs_diff = {d_ml.max():.6f}")
print(f"   mean_abs_diff= {d_ml.mean():.6f}")
rows = np.where(d_ml.max(axis=1) > 1e-6)[0]
print(f"   差异色块数(>1e-6) = {len(rows)}")
for r in rows:
    print(f"   #{r}(1-based {r+1})  MT={mt_rgb[r]}  PY={py_ml[r]}  diff={d_ml[r].max():.6f}  Lab={Lab[r]}")

print()
print("=" * 70)
print("③ MATLAB vs Python(fast 语义) RGB 差异")
d_fast = np.abs(mt_rgb - py_fast)
print(f"   max_abs_diff = {d_fast.max():.6f}")
print(f"   差异色块数(>1e-6) = {len(np.where(d_fast.max(axis=1) > 1e-6)[0])}")
