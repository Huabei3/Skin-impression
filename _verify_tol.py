# -*- coding: utf-8 -*-
"""决定性验证：tol_scalar 的 max(abs) vs max（MATLAB 原语义）是否导致 foreground 分组差异。

MATLAB  lut3d_xyz2rgbKDitp1.m L35:  uniquetol(Lab, 0.01/max(max(Lab)), ...)
Python  lut_gpu._uniquetol_matlab L92: tol_scalar = 0.01/np.max(np.abs(Lab))   <-- 多了一个 abs

若 Lab 有负值且 |负值| > 最大正值，则 max(abs) > max，Python 容差偏小 -> 分组偏多。
"""
import sys
import numpy as np
import scipy.io as sio
import cv2

PY = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
sys.path.insert(0, PY)
from mask import read_bull
from matlab_resize import imresize_matlab

MAT = BASE + r"\I_render_stimuli\rendered\phase2\i\f01i"
stem = "H3K_01[59.0378,23.8328,43.1617]"

xyz2 = sio.loadmat(f"{MAT}\\{stem}.mat")["xyz2_img"]  # (365,274,3)
h, w = xyz2.shape[:2]
X = xyz2.reshape(-1, 3)

# mask -> resize 到 (h,w) 再 read_bull（对齐 main_i.py: _imresize_div 用 ceil(H/6)）
bull = cv2.imread(BASE + r"\I_render_stimuli\mask\f01i\H3K.JPG", cv2.IMREAD_UNCHANGED)
bull = cv2.cvtColor(bull, cv2.COLOR_BGR2RGB)
bull = imresize_matlab(bull, [h, w])
logicalIndex, _ = read_bull(bull, True)  # True=背景

print(f"bull shape={bull.shape}, 像素总数={logicalIndex.size}")
print(f"背景(logicalIndex)={logicalIndex.sum()}, 前景(~logicalIndex)={(~logicalIndex).sum()}")

# LUT 内部 Lab（XYZw 白点）
lut = sio.loadmat(BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat")
XYZw = np.asarray(lut["XYZw"], dtype=np.float64).reshape(1, 3)


def xyz2lab_lut(xyz):
    xyz_w = xyz / XYZw
    thr = (6.0 / 29.0) ** 3
    f = np.where(xyz_w > thr, np.cbrt(xyz_w), (841.0 / 108.0) * xyz_w + 4.0 / 29.0)
    L = 116.0 * f[:, 1] - 16.0
    a = 500.0 * (f[:, 0] - f[:, 1])
    b = 200.0 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b], axis=1)


def uniquetol_groups(Lab, tol_scalar):
    """排序贪心分组，返回 inverse。data_scale 按列 max(abs)（对齐 MATLAB uniquetol 默认）。"""
    data_scale = np.max(np.abs(Lab), axis=0)
    actual_tol = tol_scalar * data_scale
    M = Lab.shape[0]
    order = np.lexsort((Lab[:, 2], Lab[:, 1], Lab[:, 0]))
    sorted_Lab = Lab[order]
    group = np.empty(M, dtype=np.int64)
    ng = 0
    anchor = None
    for i in range(M):
        row = sorted_Lab[i]
        if i == 0 or not np.all(np.abs(row - anchor) <= actual_tol):
            anchor = row
            ng += 1
        group[i] = ng - 1
    inv = np.empty(M, dtype=np.int64)
    inv[order] = group
    return inv, ng


for name, idx in [("前景 ~logicalIndex", ~logicalIndex), ("背景 logicalIndex", logicalIndex)]:
    if idx.sum() == 0:
        print(f"\n{name}: 0 像素，跳过")
        continue
    Lab = xyz2lab_lut(X[idx])
    mx = float(np.max(Lab))
    mx_abs = float(np.max(np.abs(Lab)))
    mn = float(np.min(Lab))
    print(f"\n===== {name} =====")
    print(f"  Lab min={mn:.6g}  max={mx:.6g}  max|abs|={mx_abs:.6g}")
    print(f"  min 通道: L={Lab[:,0].min():.4g} a={Lab[:,1].min():.4g} b={Lab[:,2].min():.4g}")
    print(f"  max 通道: L={Lab[:,0].max():.4g} a={Lab[:,1].max():.4g} b={Lab[:,2].max():.4g}")
    print(f"  max(Lab)==max|abs| ? {mx == mx_abs}  (差异={mx_abs-mx:.6g})")

    tol_mat = 0.01 / mx          # MATLAB 原语义
    tol_py = 0.01 / mx_abs       # Python bug
    inv_mat, ng_mat = uniquetol_groups(Lab, tol_mat)
    inv_py, ng_py = uniquetol_groups(Lab, tol_py)
    print(f"  MATLAB 语义(max)   分组数={ng_mat}")
    print(f"  Python bug(max|abs|)分组数={ng_py}")
    diff = inv_mat != inv_py
    print(f"  分组不同像素数 = {diff.sum()}")

    # 3 个关注像素
    pixels = [(40, 171), (44, 215), (93, 259)]
    for (r, c) in pixels:
        # 该像素在 ~logicalIndex 子数组里的位置
        full = r * w + c
        subpos = int(np.searchsorted(np.flatnonzero(idx), full))
        if subpos < idx.sum() and np.flatnonzero(idx)[subpos] == full:
            print(f"    ({r},{c}) matlab组={inv_mat[subpos]} python组={inv_py[subpos]} "
                  f"Lab={Lab[subpos]}")
