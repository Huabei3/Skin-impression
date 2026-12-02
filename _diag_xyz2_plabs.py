# -*- coding: utf-8 -*-
"""二分定位：P_labs 逐位检查 + xyz2(LUT输入) 逐位对比 + outnew(LUT输出) 逐位对比 + lab2 对比。"""
import numpy as np
import scipy.io as sio

BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
M_DIR = BASE + r"\I_render_stimuli\rendered\phase2\i\f01i"
P_DIR = BASE + r"\I_render_stimuli\rendered_python\phase2\i\f01i"
STEM = "H3K_01[59.0378,23.8328,43.1617]"

# ---- 1. P_labs（同一 datafile）----
lut = sio.loadmat(BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat")
P_labs = np.asarray(lut["P_labs"], dtype=np.float64)
rgb = np.asarray(lut["rgb"], dtype=np.float64)
XYZw = np.asarray(lut["XYZw"], dtype=np.float64)
print("== 1. P_labs (data_ipv30_phase2_3.mat) ==")
print("  shape", P_labs.shape, "dtype", P_labs.dtype)
print("  NaN", int(np.isnan(P_labs).sum()), "Inf", int(np.isinf(P_labs).sum()))
print("  range L[%.6f, %.6f] a[%.6f, %.6f] b[%.6f, %.6f]" % (
    P_labs[:, 0].min(), P_labs[:, 0].max(),
    P_labs[:, 1].min(), P_labs[:, 1].max(),
    P_labs[:, 2].min(), P_labs[:, 2].max()))
print("  rgb shape", rgb.shape, "XYZw", XYZw.ravel())

# ---- 2. xyz2_img（LUT 输入前）----
m_xyz2 = sio.loadmat(M_DIR + "\\" + STEM + ".mat")["xyz2_img"].astype(np.float64)
p_xyz2 = sio.loadmat(P_DIR + "\\" + STEM + ".mat")["xyz2_img"].astype(np.float64)
print("\n== 2. xyz2_img (LUT 输入) ==")
print("  shapes", m_xyz2.shape, p_xyz2.shape)
d = np.abs(m_xyz2 - p_xyz2)
print("  max abs diff = %.6g" % d.max())
print("  diff pixels (>1e-9) = %d" % int(np.sum(np.any(d > 1e-9, axis=2))))

# ---- 2b. lab2_img（LUT 之前更上游）----
m_lab2 = sio.loadmat(M_DIR + "\\" + STEM + "_lab2.mat")["lab2_img"].astype(np.float64)
p_lab2 = sio.loadmat(P_DIR + "\\" + STEM + "_lab2.mat")["lab2_img"].astype(np.float64)
d_lab2 = np.abs(m_lab2 - p_lab2)
print("\n== 2b. lab2_img (更上游) ==")
print("  shapes", m_lab2.shape, p_lab2.shape)
print("  max abs diff = %.6g" % d_lab2.max())
print("  diff pixels (>1e-9) = %d" % int(np.sum(np.any(d_lab2 > 1e-9, axis=2))))

# ---- 3. outnew_img（LUT 输出）----
m_out = sio.loadmat(M_DIR + "\\" + STEM + "_outnew.mat")["outnew_img"].astype(np.float64)
p_out = sio.loadmat(P_DIR + "\\" + STEM + "_outnew.mat")["outnew_img"].astype(np.float64)
print("\n== 3. outnew_img (LUT 输出) ==")
print("  shapes", m_out.shape, p_out.shape)
d_out = np.abs(m_out - p_out)
print("  max abs diff = %.6g" % d_out.max())
mask = np.any(d_out > 1e-9, axis=2)
print("  diff pixels (>1e-9) = %d" % int(np.sum(mask)))
# 大差异（>1e-3，即 ~0.25 gray）与最大差异像素
rowmax = d_out.max(axis=2)
big = np.where(rowmax > 1e-3)
print("  大差异(>1e-3) 像素数 = %d" % len(big[0]))
order = np.argsort(rowmax.ravel())[::-1][:10]
for flat in order:
    r, c = np.unravel_index(flat, rowmax.shape)
    print("    [%3d,%3d] M=%.6f P=%.6f  diff=%.6f" % (
        r, c, m_out[r, c, :].max(), p_out[r, c, :].max(), rowmax[r, c]))
