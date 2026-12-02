# -*- coding: utf-8 -*-
"""比较两侧的中间产物 .mat（.mat 数值是否一致，用以判定 jpg 差异来源）。"""
import os
import numpy as np
import scipy.io as sio

BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli"
NAME = "rs05_33[46.1712,13.2489,24.9262]"

FILES = {
    "xyz2(.mat)": (
        os.path.join(BASE, "rendered_python", "phase2", "rs", "f04r", "small", "no_uni", NAME + ".mat"),
        os.path.join(BASE, "rendered", "phase2", "rs", "f04r", "small", "no_uni", NAME + ".mat"),
    ),
    "outnew(_outnew.mat)": (
        os.path.join(BASE, "rendered_python", "phase2", "rs", "f04r", "small", "no_uni", NAME + "_outnew.mat"),
        os.path.join(BASE, "rendered", "phase2", "rs", "f04r", "small", "no_uni", NAME + "_outnew.mat"),
    ),
    "noFaceRGB cache": (
        os.path.join(BASE, "rendered_python", "phase2", "rs", "f04r", "small", "no_uni", "noFaceRGB", "rs05.mat"),
        os.path.join(BASE, "rendered", "phase2", "rs", "f04r", "small", "no_uni", "noFaceRGB", "rs05.mat"),
    ),
}


def load(p):
    try:
        return sio.loadmat(p, squeeze_me=False)
    except Exception as e:  # noqa
        print(f"    !! loadmat 失败: {e}")
        return None


for tag, (pa, pb) in FILES.items():
    print("=" * 78)
    print(f"[{tag}]")
    ea, eb = os.path.exists(pa), os.path.exists(pb)
    print(f"  exists: python={ea} matlab={eb}")
    if not (ea and eb):
        continue
    ma, mb = load(pa), load(pb)
    if ma is None or mb is None:
        continue
    ka = sorted(k for k in ma if not k.startswith("__"))
    kb = sorted(k for k in mb if not k.startswith("__"))
    print(f"  keys python={ka}")
    print(f"  keys matlab={kb}")
    for k in [k for k in ka if k in kb]:
        a, b = np.asarray(ma[k]), np.asarray(mb[k])
        if a.shape != b.shape:
            print(f"  - {k}: shape 不一致 py={a.shape} ml={b.shape}")
            continue
        if a.dtype.kind in "US" or b.dtype.kind in "US":
            sa = a.ravel().tolist() if a.size < 20 else f"<{a.size} elems>"
            sb = b.ravel().tolist() if b.size < 20 else f"<{b.size} elems>"
            same = (a.ravel() == b.ravel()).all()
            print(f"  - {k}: str/obj dtype={a.dtype}/{b.dtype} 完全相同={same}")
            if not same:
                print(f"      py({a.shape})={str(sa)[:200]}")
                print(f"      ml({b.shape})={str(sb)[:200]}")
            continue
        af, bf = a.astype(np.float64), b.astype(np.float64)
        d = np.abs(af - bf)
        fully = np.array_equal(a, b)
        print(f"  - {k}: shape={a.shape} dtype py={a.dtype} ml={b.dtype} bitwise相同={fully}")
        print(f"      max|d|={d.max():.10g}  mean|d|={d.mean():.10g}  "
              f"不等元素={int((d > 0).sum())}/{d.size}")
        if d.max() > 0:
            idx = np.unravel_index(np.argmax(d), d.shape)
            print(f"      最大差位置 {idx}: py={af[idx]:.10g} ml={bf[idx]:.10g}")
            print(f"      py 值域 [{af.min():.6g}, {af.max():.6g}]  "
                  f"ml 值域 [{bf.min():.6g}, {bf.max():.6g}]")
print("=" * 78)
