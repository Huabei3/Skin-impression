# -*- coding: utf-8 -*-
"""正确对比：Python lut3d(matlab语义) 0~255 输出 vs MATLAB noFaceRGB 缓存(0~255) / outnew(0~1)。"""
import sys
import numpy as np
import scipy.io as sio
import cv2

PY = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
sys.path.insert(0, PY)
from mask import read_bull
from matlab_resize import imresize_matlab
from lut_gpu import lut3d_xyz2rgbKDitp1

MAT = BASE + r"\I_render_stimuli\rendered\phase2\i\f01i"
stem = "H3K_01[59.0378,23.8328,43.1617]"
xyz2 = sio.loadmat(f"{MAT}\\{stem}.mat")["xyz2_img"]
outnew_mat = sio.loadmat(f"{MAT}\\{stem}_outnew.mat")["outnew_img"]  # 0~1
noface_mat = sio.loadmat(f"{MAT}\\noFaceRGB\\H3K.mat")["noFaceRGB"]  # 0~255 缓存
h, w = xyz2.shape[:2]

bull = cv2.imread(BASE + r"\I_render_stimuli\mask\f01i\H3K.JPG", cv2.IMREAD_UNCHANGED)
bull = cv2.cvtColor(bull, cv2.COLOR_BGR2RGB)
bull = imresize_matlab(bull, [h, w])
logicalIndex, _ = read_bull(bull, True)

datafile = BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat"

# 分别跑 background 和 foreground（matlab 语义，0~255 原始输出）
X = xyz2.reshape(-1, 3)
py_noface, _ = lut3d_xyz2rgbKDitp1(X[logicalIndex], datafile=datafile, dedup_mode="matlab", device="cpu")
py_bull, _ = lut3d_xyz2rgbKDitp1(X[~logicalIndex], datafile=datafile, dedup_mode="matlab", device="cpu")

# MATLAB noFaceRGB 缓存形状检查
print(f"MATLAB noFaceRGB 缓存 shape={noface_mat.shape}, dtype={noface_mat.dtype}, 值域=[{noface_mat.min():.3g},{noface_mat.max():.3g}]")
print(f"py_noface shape={py_noface.shape}, 值域=[{py_noface.min():.3g},{py_noface.max():.3g}]")

# ① Python 重算 vs MATLAB 缓存（都是 0~255）
if noface_mat.shape[0] == py_noface.shape[0]:
    d_bg = np.abs(noface_mat - py_noface).max(axis=1)
    print(f"\n① background: MATLAB缓存 vs Python重算(0~255)")
    print(f"   max|diff|={d_bg.max():.6g} gray, >0像素={np.sum(d_bg>0)}, >0.5gray={np.sum(d_bg>0.5)}")
else:
    print(f"\n① 形状不匹配，跳过缓存对比")

# ② MATLAB outnew 的 background 部分 vs Python 重算/255
out_bg = outnew_mat.reshape(-1, 3)[logicalIndex]
d2 = np.abs(out_bg - py_noface / 255.0).max(axis=1) * 255
print(f"\n② background: MATLAB outnew(0~1) vs Python重算/255 -> 转 gray")
print(f"   max|diff|={d2.max():.6g} gray, >0像素={np.sum(d2>0)}, >0.5gray={np.sum(d2>0.5)}")

# ③ foreground
out_fg = outnew_mat.reshape(-1, 3)[~logicalIndex]
d3 = np.abs(out_fg - py_bull / 255.0).max(axis=1) * 255
print(f"\n③ foreground: MATLAB outnew vs Python重算 -> 转 gray")
print(f"   max|diff|={d3.max():.6g} gray, >0像素={np.sum(d3>0)}, >0.5gray={np.sum(d3>0.5)}")

# 3 个关注像素（background）
pixels = [(40, 171), (44, 215), (93, 259)]
bg_pos = np.flatnonzero(logicalIndex)
print(f"\n④ 关注像素对比（转 gray）:")
for (r, c) in pixels:
    full = r * w + c
    sub = int(np.searchsorted(bg_pos, full))
    mat_rgb = out_bg[sub] * 255
    py_rgb = py_noface[sub]
    print(f"   ({r},{c}) MATLAB={mat_rgb}  Python={py_rgb}  diff={py_rgb-mat_rgb}")
