# -*- coding: utf-8 -*-
"""逐像素对比两个 outnew_img 经 matrix==3 逻辑 (RGB->XYZ->Lab) 后的 Lab 色差。

复刻 img_AddRender_simp.m 的 matrix==3 分支:
    out = out * 255;
    xyz1 = lut3d_rgb2xyz1(out, datai_file);   % F-order reshape + interp3(交换 X/Y 轴) + lab2xyz2
    [lab1] = xyz2lab(xyz1,'user',wd65_scaled); % wd65_scaled = [94.813,100,107.262]/100 * XYZw(2)

输出: 统计 + 汇总 xlsx（多 sheet）
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.interpolate import RegularGridInterpolator

PY_DIR = Path(r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python")
sys.path.insert(0, str(PY_DIR))

from color_utils import xyz2lab, lab2xyz2, deltaE2000  # noqa: E402

MATLAB_OUTNEW = Path(r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered\phase2\i\f04i\H3K_01[57.8574,22.2237,44.4424]_outnew.mat")
PYTHON_OUTNEW = Path(r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered_python\phase2\i\f04i\H3K_01[57.8574,22.2237,44.4424]_outnew.mat")
DATAI_FILE = Path(r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\A_characterization\display_model\datai_ipv30_phase2_3.mat")
OUT_XLSX = Path(r"D:\work\VIVOSkinExpe\deepskin\_outnew_lab_diff.xlsx")

WD65 = np.array([94.813, 100.000, 107.262], dtype=np.float64)


def load_outnew(p: Path) -> np.ndarray:
    d = loadmat(str(p))
    return np.asarray(d["outnew_img"], dtype=np.float64)   # (H,W,3) [0,1]


def lut3d_rgb2xyz1(RGB: np.ndarray, d: dict) -> np.ndarray:
    """RGB(0-255, Mx3) -> XYZ，完整 MATLAB 语义（F-order reshape + 交换 X/Y 轴）。"""
    cubeL = int(np.asarray(d["cubeL"]).flatten()[0])
    lablut = np.asarray(d["lablut"], dtype=np.float64)          # (cubeL^3, 3)
    XYZw = np.asarray(d["XYZw"], dtype=np.float64).reshape(1, 3)

    grid = np.linspace(0.0, 255.0, cubeL)
    pts = (grid, grid, grid)
    # MATLAB reshape 为 column-major -> order='F'
    lutL = lablut[:, 0].reshape(cubeL, cubeL, cubeL, order="F")
    lutA = lablut[:, 1].reshape(cubeL, cubeL, cubeL, order="F")
    lutB = lablut[:, 2].reshape(cubeL, cubeL, cubeL, order="F")
    # MATLAB interp3(m,j,k,lut, Xq,Yq,Zq) 实际取 lut(Yq,Xq,Zq) -> 查询点列交换 [G,R,B]
    V = RGB[:, [1, 0, 2]]
    lout = RegularGridInterpolator(pts, lutL, method="linear",
                                   bounds_error=False, fill_value=None)(V)
    aout = RegularGridInterpolator(pts, lutA, method="linear",
                                   bounds_error=False, fill_value=None)(V)
    bout = RegularGridInterpolator(pts, lutB, method="linear",
                                   bounds_error=False, fill_value=None)(V)
    P = np.column_stack([lout, aout, bout])                     # (M,3) Lab
    return lab2xyz2(P, "user", XYZw)


def rgb_to_lab(img01: np.ndarray, lut: dict) -> np.ndarray:
    """matrix==3 分支: out*255 -> lut3d_rgb2xyz1 -> xyz2lab('user', wd65_scaled)。"""
    h, w, _ = img01.shape
    out = (img01.reshape(-1, 3) * 255.0)                        # (M,3) [0,255]
    xyz1 = lut3d_rgb2xyz1(out, lut)
    XYZw_LUT = np.asarray(lut["XYZw"], dtype=np.float64).reshape(3)
    wd65_scaled = WD65 / 100.0 * XYZw_LUT[1]                    # 标量缩放
    lab1 = xyz2lab(xyz1, "user", wd65_scaled)
    return lab1.reshape(h, w, 3)


def main():
    print("=== 加载 datai LUT ===")
    lut = loadmat(str(DATAI_FILE))
    print(f"datai: {DATAI_FILE.name}")
    print(f"  cubeL={int(np.asarray(lut['cubeL']).flatten()[0])}, method={lut['method']}")
    print(f"  XYZw={np.asarray(lut['XYZw']).flatten()}")

    print("\n=== 加载两个 outnew_img ===")
    imgA = load_outnew(MATLAB_OUTNEW)   # MATLAB rendered/
    imgB = load_outnew(PYTHON_OUTNEW)   # Python rendered_python/
    assert imgA.shape == imgB.shape, f"shape 不一致: {imgA.shape} vs {imgB.shape}"
    print(f"shape={imgA.shape}, 值域 A=[{imgA.min():.4f},{imgA.max():.4f}] B=[{imgB.min():.4f},{imgB.max():.4f}]")

    print("\n=== RGB -> XYZ -> Lab (matrix==3 逻辑) ===")
    labA = rgb_to_lab(imgA, lut)
    labB = rgb_to_lab(imgB, lut)

    m = labA.reshape(-1, 3)
    n = labB.reshape(-1, 3)

    print("\n=== Lab 逐通道差异 (A=MATLAB, B=Python) ===")
    for i, ch in enumerate(["L*", "a*", "b*"]):
        d = np.abs(m[:, i] - n[:, i])
        print(f"  {ch}: max={d.max():.4f}  mean={d.mean():.6f}  p95={np.percentile(d, 95):.4f}  p99={np.percentile(d, 99):.4f}")

    print("\n=== 逐像素 CIEDE2000 色差 ===")
    de00, _ = deltaE2000(m, n)
    print(f"  dE00: max={de00.max():.4f}  mean={de00.mean():.6f}  median={np.median(de00):.4f}")
    print(f"        p95={np.percentile(de00, 95):.4f}  p99={np.percentile(de00, 99):.4f}")
    print(f"  dE00==0: {(de00 == 0).sum()} / {de00.size} = {(de00 == 0).mean() * 100:.2f}%")
    for thr in [0.1, 0.5, 1.0, 2.0, 3.0, 5.0]:
        print(f"  dE00 > {thr}: {(de00 > thr).sum()} / {de00.size} = {(de00 > thr).mean() * 100:.4f}%")

    print("\n=== 欧氏距离 dE76 ===")
    de76 = np.linalg.norm(m - n, axis=1)
    print(f"  dE76: max={de76.max():.4f}  mean={de76.mean():.6f}  p95={np.percentile(de76, 95):.4f}  p99={np.percentile(de76, 99):.4f}")

    # ---- 保存汇总 xlsx ----
    hist, edges = np.histogram(de00, bins=[0, 0.1, 0.5, 1, 2, 3, 5, 10, 20, 50, np.inf])
    stats = pd.DataFrame({
        "metric": ["dE00_max", "dE00_mean", "dE00_median", "dE00_p95", "dE00_p99",
                   "dE76_max", "dE76_mean", "dL_max", "da_max", "db_max"],
        "value": [de00.max(), de00.mean(), np.median(de00), np.percentile(de00, 95),
                  np.percentile(de00, 99), de76.max(), de76.mean(),
                  np.abs(m[:, 0] - n[:, 0]).max(), np.abs(m[:, 1] - n[:, 1]).max(),
                  np.abs(m[:, 2] - n[:, 2]).max()],
    })
    hist_df = pd.DataFrame({
        "dE00_from": edges[:-1], "dE00_to": edges[1:], "pixels": hist,
        "pct": hist / de00.size * 100,
    })
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        stats.to_excel(writer, sheet_name="stats", index=False)
        hist_df.to_excel(writer, sheet_name="dE00_hist", index=False)
    print(f"\n已保存汇总: {OUT_XLSX}")


if __name__ == "__main__":
    main()
