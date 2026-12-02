# -*- coding: utf-8 -*-
"""验证 np.abs bug 是否触发：背景 Lab 的 max(max(Lab)) vs max(max(abs(Lab)))。"""
import sys, glob
import numpy as np
import scipy.io as sio
import cv2

PYDIR = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
sys.path.insert(0, PYDIR)
from color_utils import xyz2lab
from mask import read_bull
from matlab_resize import imresize_matlab
from data_io import imread

BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
I_ROOT = BASE + r"\I_render_stimuli"

# ---- 加载 xyz2（MATLAB 侧，两侧一致）----
xyz2 = sio.loadmat(I_ROOT + r"\rendered\phase2\i\f01i\H3K_01[59.0378,23.8328,43.1617].mat")["xyz2_img"].astype(np.float64)
m, n, _ = xyz2.shape
print("xyz2_img shape", xyz2.shape)

# ---- 加载 XYZw ----
lut = sio.loadmat(BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat")
XYZw = np.asarray(lut["XYZw"], dtype=np.float64).reshape(1, 3)
print("XYZw", XYZw.ravel())

# ---- 加载 bull mask（f01i，if_wei=1）----
mask_files = glob.glob(I_ROOT + r"\mask\f01i\H3K.*")
print("mask files:", [mf.split('\\')[-1] for mf in mask_files])
bull = imread(mask_files[0])  # 与 main_i.py 完全一致
print("bull raw shape", bull.shape, "dtype", bull.dtype, "max", bull.max())
bull_rs = imresize_matlab(bull, [m, n])
print("bull resized shape", bull_rs.shape, "dtype", bull_rs.dtype, "max", bull_rs.max())

logicalIndex, _ = read_bull(bull_rs, if_wei=True)
print("背景(logicalIndex=True) 像素数:", int(logicalIndex.sum()), "/", logicalIndex.size)

# ---- 背景 Lab = xyz2lab(xyz2[logicalIndex], 'user', XYZw) ----
xyz2_flat = xyz2.reshape(m * n, 3)
Lab_bg = xyz2lab(xyz2_flat[logicalIndex], "user", XYZw)
print("\nLab_bg shape", Lab_bg.shape)
print("  L range [%.4f, %.4f]" % (Lab_bg[:, 0].min(), Lab_bg[:, 0].max()))
print("  a range [%.4f, %.4f]" % (Lab_bg[:, 1].min(), Lab_bg[:, 1].max()))
print("  b range [%.4f, %.4f]" % (Lab_bg[:, 2].min(), Lab_bg[:, 2].max()))
print("  a<0 像素数:", int((Lab_bg[:, 1] < 0).sum()))
print("  b<0 像素数:", int((Lab_bg[:, 2] < 0).sum()))

mx = float(Lab_bg.max())
mxabs = float(np.abs(Lab_bg).max())
print("\nmax(max(Lab))      = %.6f" % mx)
print("max(max(abs(Lab))) = %.6f" % mxabs)
print("是否相等:", "相等(不触发)" if mx == mxabs else "不相等 -> np.abs BUG 触发！")
print("MATLAB tol_scalar = %.10f" % (0.01 / mx))
print("Python tol_scalar = %.10f" % (0.01 / mxabs))
print("tol_scalar 相对差 = %.6f%%" % (100 * abs(mx - mxabs) / mx))
