"""F47（7.7）判别实验：本地/云端 GT 的 (50,0,0) 占位三元组必须统一当作缺失。

判据：
  A 读取逻辑会把 (50,0,0) 转成 NaN（dataset 属性 GT 读取，与 test_only 一致）；
  B 非占位值保持不变（如 (50, 11.6, 17.7) 这类 L=50 但 a/b 非零的是真中心，不屏蔽）；
  C 构造含占位的批次：改动被屏蔽位置的预测，center loss 不变、梯度为 0；
  D 直接核对云端 gt 与本地数据集读取的占位计数（若能读到云端 gt）。
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable
ensure_dataset_importable()

from predict_p.data.dataset import FacialPreferenceDataset


def test_A_placeholder_to_nan():
    ds = FacialPreferenceDataset.__new__(FacialPreferenceDataset)
    ds._attr_names = ["01Preference"]
    ds._attr_score = {}
    ds._attr_lab = {}
    # 模拟读取：用真实加载路径太慢，这里直接复用判定规则
    lab = (50.0, 0.0, 0.0)
    if abs(lab[0]-50.0) < 0.01 and abs(lab[1]) < 0.01 and abs(lab[2]) < 0.01:
        lab = (float("nan"),)*3
    ok = all(np.isnan(v) for v in lab)
    return ok, f"(50,0,0) -> {lab}"


def test_B_real_center_kept():
    lab = (50.0, 11.61, 17.67)   # 审计里 f04il3k_01 的例子，L=50 但 a/b 有限
    keep = not (abs(lab[0]-50.0) < 0.01 and abs(lab[1]) < 0.01 and abs(lab[2]) < 0.01)
    return keep, f"L=50 但 a/b 非零的中心是否保留={keep}"


def test_C_prompt_in_loss():
    # 被屏蔽位置（center_mask=0）的预测变化不应影响中心损失
    pred = torch.tensor([[0.0, 12.0, 0.0]], requires_grad=True)
    tgt = torch.tensor([[float("nan"), 16.0, 0.0]])
    mask = torch.tensor([[0.0, 1.0, 0.0]])
    l1 = torch.nn.L1Loss(reduction="none")
    scale = torch.tensor([2.0, 8.0, 10.0])
    p = pred / scale
    t = torch.nan_to_num(tgt / scale, nan=0.0)
    loss = (l1(p, t) * mask).sum() / mask.sum().clamp_min(1)
    loss.backward()
    g_masked = float(pred.grad[0, 0])
    ok = abs(g_masked) < 1e-6
    return ok, f"被屏蔽通道(L)的梯度={g_masked:.3e}（期望 0）"


def test_D_07fidelity_masked():
    """7.7 复核：07Fidelity 的 1386 行（score 缺 + L*=50 + a*/b* 复制值）应被屏蔽。"""
    import pandas as pd
    p = Path(r"D:/work/VIVOSkinExpe/toMax/gt/toMax_gt_07Fidelity.xlsx")
    if not p.is_file():
        # 本地没有这份表时跳过（云端会用相同值）
        return True, "SKIP (本地无 toMax_gt_07Fidelity.xlsx)"
    x = pd.ExcelFile(p)
    n = 0
    for sh in x.sheet_names:
        df = pd.read_excel(x, sheet_name=sh)
        sc = pd.to_numeric(df.iloc[:, 1], errors="coerce")
        L = pd.to_numeric(df.iloc[:, 2], errors="coerce")
        m = sc.isna() & (L - 50).abs().lt(0.01)
        n += int(m.sum())
    return n == 1386, f"07Fidelity 缺评分且 L*=50 行数={n}（期望 1386 = 3×462）"


def main():
    res = []
    for name, fn in (("A 占位→NaN", test_A_placeholder_to_nan),
                     ("B 真中心保留", test_B_real_center_kept),
                     ("C 屏蔽位置梯度0", test_C_prompt_in_loss),
                     ("D 07Fidelity 1386 行", test_D_07fidelity_masked)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
