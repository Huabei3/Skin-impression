# -*- coding: utf-8 -*-
"""3 个差异像素：top8 邻居加权 RGB，枚举"第8换第9"等替换能否复现 MATLAB outnew 值。"""
import numpy as np
import scipy.io as sio

BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
lut = sio.loadmat(BASE + r"\A_characterization\display_model\data_ipv30_phase2_3.mat")
P_labs = np.asarray(lut["P_labs"], dtype=np.float64)
rgb = np.asarray(lut["rgb"], dtype=np.float64)

pixels = {
    "(40,171)": (np.array([37.11947561, 10.38636676, 24.12864211]),
                 np.array([110.8198889, 86.20461835, 60.50669534])),  # MATLAB outnew*255
    "(44,215)": (np.array([36.13279379, 9.98679456, 23.85032426]),
                 np.array([106.7182935, 83.20630065, 56.92078297])),
    "(93,259)": (np.array([37.16398924, 10.3478583, 24.56210903]),
                 np.array([111.47844148, 85.47286477, 58.41375105])),
}

for name, (lab, mat_rgb) in pixels.items():
    dist = np.sqrt(np.sum((P_labs - lab) ** 2, axis=1))
    order = np.argsort(dist, kind="stable")
    top = order[:12]  # 取 top12 便于替换枚举
    d = dist[top]

    def weighted(idx_list):
        w = 1.0 / dist[idx_list]
        w = w / w.sum()
        return (w[:, None] * rgb[idx_list]).sum(axis=0)

    py_rgb8 = weighted(top[:8])
    print(f"\n===== {name} =====")
    print(f"  MATLAB outnew*255 = {mat_rgb}")
    print(f"  Python top8 加权   = {py_rgb8}")
    print(f"  top8 邻居 idx = {top[:8]}")
    print(f"  top8 距离 = {d[:8]}")
    print(f"  d8={d[7]:.15g}  d9={d[8]:.15g}  gap={d[8]-d[7]:.6g}")

    # 枚举：把第 k 个邻居换成第 9/10/11 个，看哪个匹配 MATLAB
    best = None
    for k in range(8):
        for extra in range(8, 12):
            cand = list(top[:8])
            cand[k] = top[extra]
            v = weighted(np.array(cand))
            err = np.abs(v - mat_rgb).max()
            if best is None or err < best[0]:
                best = (err, k, extra, v)
    print(f"  最佳替换: err={best[0]:.6g} gray  (换第{best[1]}邻居->第{best[2]}邻居) -> RGB={best[3]}")

    # 也看看 top8 的 rgb 值和权重
    print(f"  top8 邻居 rgb:\n{rgb[top[:8]]}")
    print(f"  top8 权重 = {1.0/dist[top[:8]] / (1.0/dist[top[:8]]).sum()}")
