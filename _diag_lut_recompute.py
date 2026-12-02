# -*- coding: utf-8 -*-
"""决定性实验：用 Python lut3d(matlab/none/fast) 对 MATLAB xyz2 背景重算，对比 MATLAB outnew。"""
import sys
import numpy as np
import scipy.io as sio
import torch

PYDIR = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
sys.path.insert(0, PYDIR)
from lut_gpu import lut3d_xyz2rgbKDitp1
from mask import read_bull
from matlab_resize import imresize_matlab
from data_io import imread

BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
I_ROOT = BASE + r"\I_render_stimuli"
STEM = "H3K_01[59.0378,23.8328,43.1617]"
DATAFILE = BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat"

print("CUDA available:", torch.cuda.is_available())

# ---- 加载 xyz2（MATLAB 侧，两侧一致）----
xyz2 = sio.loadmat(I_ROOT + r"\rendered\phase2\i\f01i" + "\\" + STEM + ".mat")["xyz2_img"].astype(np.float64)
m, n, _ = xyz2.shape
xyz2_flat = xyz2.reshape(m * n, 3)

# ---- bull mask -> logicalIndex（背景）----
bull = imread(I_ROOT + r"\mask\f01i\H3K.JPG")
bull_rs = imresize_matlab(bull, [m, n])
logicalIndex, _ = read_bull(bull_rs, if_wei=True)
bg_xyz2 = xyz2_flat[logicalIndex]
print("背景像素数:", bg_xyz2.shape[0])

# ---- MATLAB outnew 背景部分 ----
m_out = sio.loadmat(I_ROOT + r"\rendered\phase2\i\f01i" + "\\" + STEM + "_outnew.mat")["outnew_img"].astype(np.float64)
m_out_flat = m_out.reshape(m * n, 3)
m_out_bg = m_out_flat[logicalIndex]  # 0-1 范围

# ---- 三种 dedup_mode 重算 ----
for mode in ["matlab", "none", "fast"]:
    RGB_bg, _ = lut3d_xyz2rgbKDitp1(bg_xyz2, DATAFILE, dedup_mode=mode)  # 0-255
    RGB_bg_01 = RGB_bg / 255.0  # 对齐 outnew 的 0-1
    d = np.abs(RGB_bg_01 - m_out_bg)
    print("\n[mode=%s] Python重算 vs MATLAB outnew (background)" % mode)
    print("  max abs diff      = %.6g" % d.max())
    print("  diff px (>1e-9)   = %d" % int(np.sum(np.any(d > 1e-9, axis=1))))
    print("  diff px (>1e-6)   = %d" % int(np.sum(np.any(d > 1e-6, axis=1))))
    print("  diff px (>1e-3)   = %d" % int(np.sum(np.any(d > 1e-3, axis=1))))
