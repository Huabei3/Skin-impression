# -*- coding: utf-8 -*-
"""验证根因：xyz2lab 中 cbrt vs pow(1/3) 的 1~2ulp 差异，是否导致 uniquetol 分组跳变。"""
import sys
import numpy as np
import scipy.io as sio

PY = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
sys.path.insert(0, PY)

from lut_gpu import _uniquetol_matlab

MAT = BASE + r"\I_render_stimuli\rendered\phase2\i\f01i"
stem = "H3K_01[59.0378,23.8328,43.1617]"

xyz2 = sio.loadmat(f"{MAT}\\{stem}.mat")["xyz2_img"]  # (365,274,3)
h, w = xyz2.shape[:2]
X = xyz2.reshape(-1, 3)  # (M,3)

lut = sio.loadmat(BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat")
XYZw = np.asarray(lut["XYZw"], dtype=np.float64).reshape(1, 3)

def lab_cbrt(xyz):
    xyz_w = xyz / XYZw
    thr = (6.0 / 29.0) ** 3
    f = np.where(xyz_w > thr, np.cbrt(xyz_w), (841.0 / 108.0) * xyz_w + 4.0 / 29.0)
    L = 116.0 * f[:, 1] - 16.0
    a = 500.0 * (f[:, 0] - f[:, 1])
    b = 200.0 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b], axis=1)

def lab_pow13(xyz):
    xyz_w = xyz / XYZw
    thr = (6.0 / 29.0) ** 3
    f = np.where(xyz_w > thr, xyz_w ** (1.0 / 3.0),
                 (841.0 / 108.0) * xyz_w + 4.0 / 29.0)
    L = 116.0 * f[:, 1] - 16.0
    a = 500.0 * (f[:, 0] - f[:, 1])
    b = 200.0 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b], axis=1)

Lc = lab_cbrt(X)
Lp = lab_pow13(X)

print("=" * 72)
print("① cbrt vs pow(1/3) 的 Lab 差异（LUT 内部，XYZw 白点）")
d = np.abs(Lc - Lp)
print(f"   max |dLab| = {d.max():.6g}")
print(f"   mean       = {d.mean():.6g}")
print(f"   |dLab|>0 像素数 = {np.sum(d.max(axis=1) > 0)}")

# 分组
_, _, inv_c = _uniquetol_matlab(Lc)
_, _, inv_p = _uniquetol_matlab(Lp)
print()
print("=" * 72)
print("② 两种 Lab 的 uniquetol 分组差异")
print(f"   cbrt 分组数   = {inv_c.max()+1}")
print(f"   pow  分组数   = {inv_p.max()+1}")
diff_group = inv_c != inv_p
print(f"   分组不同像素数 = {diff_group.sum()}")

# 3 个关注像素
pixels = [(40,171),(44,215),(93,259)]
print()
print("③ 3 个关注像素的分组号对比")
for (r, c) in pixels:
    idx = r * w + c
    print(f"   ({r},{c})  cbrt组={inv_c[idx]}  pow组={inv_p[idx]}  "
          f"Lab_c={Lc[idx]}  Lab_p={Lp[idx]}  |dLab|={d[idx].max():.3g}")

# 分组不同像素的 Lab 差值分布（看是否都是"边界像素"）
if diff_group.sum() > 0:
    print()
    print("④ 分组不同像素的 |dLab| 分布")
    dd = d[diff_group].max(axis=1)
    print(f"   min={dd.min():.3g}  max={dd.max():.3g}  mean={dd.mean():.3g}")
    # 这些像素的 Lab 与容差的关系
    data_scale = np.max(np.abs(Lc), axis=0)
    tol_scalar = 0.01 / float(np.max(Lc))
    actual_tol = tol_scalar * data_scale
    print(f"   actual_tol = {actual_tol}")
