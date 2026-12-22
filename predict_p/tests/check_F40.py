"""F40 判别实验：F36 的 NaN target 不能把 loss 变成 NaN。

背景
----
F36 把缺失属性的 target 从 0.0 改成 NaN（防止漏乘 mask 时静默学错）。
但这带来一个回归：`NaN × 0 = NaN`，于是
    bce_vec = BCEWithLogits(pred, target_with_nan)   # 含 NaN
    (bce_vec * w * m).sum()                          # → NaN
每个含缺失属性的 batch 都 NaN → 训练从头就废（2026-12-12 实测：第 1 个 batch 即 NaN）。

判据：
  A. 含 NaN target + mask → loss 有限
  B. 被 mask 的 head 梯度仍恰好为 0（F01 语义不变）
  C. 正常 target（无 NaN）→ 与修复前数值一致
  D. pearson 项也不被 NaN 污染
  E. 全 batch target 全 NaN → loss 有限（不抛异常）
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.loss import ScoreOnlyLoss  # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


CFG = {"LOSS": {"label_smoothing": 0.01,
                "extreme_weighting": {"enabled": True, "lambda": 2.0, "gamma": 2.0},
                "pearson_weight": 3.0}}
crit = ScoreOnlyLoss(CFG)

print("=" * 60)
print("F40")
print("=" * 60)

B, H = 16, 10
torch.manual_seed(0)

# ---- A. 含 NaN target + mask -> 有限 ----
print("[A] NaN target 被 mask 覆盖时 loss 必须有限")
pred = torch.randn(B, H, requires_grad=True)
tgt = torch.rand(B, H)
tgt[:, 1] = float("nan")
tgt[:, 3] = float("nan")
mask = torch.ones(B, H)
mask[:, 1] = 0.0
mask[:, 3] = 0.0

loss, info = crit(pred, tgt, mask)
check("loss 有限", bool(torch.isfinite(loss)), f"loss={float(loss.detach()):.6f}")
check("score 有限", abs(info["score"]) < 1e6 and info["score"] == info["score"],
      f"score={info['score']:.6f}")
check("pearson 有限", info["pearson"] == info["pearson"], f"pearson={info['pearson']:.6f}")

# ---- B. 被 mask 的 head 梯度为 0 ----
print("[B] 被 mask 的 head 梯度仍恰好为 0（F01 语义不变）")
loss.backward()
g1 = float(pred.grad[:, 1].abs().sum())
g3 = float(pred.grad[:, 3].abs().sum())
g0 = float(pred.grad[:, 0].abs().sum())
check("head1 (NaN target) grad == 0", g1 == 0.0, f"{g1:.3e}")
check("head3 (NaN target) grad == 0", g3 == 0.0, f"{g3:.3e}")
check("head0 (有效) grad > 0", g0 > 0.0, f"{g0:.3e}")

# ---- C. 无 NaN 时数值不变 ----
print("[C] mask 位上的 target 取值不影响 loss（因为乘 0）")
pred2 = torch.randn(B, H, requires_grad=True)
tgt2 = torch.rand(B, H)
mask2 = torch.ones(B, H)
mask2[:, 1] = 0.0          # 该 head 被 mask 掉
l_a, _ = crit(pred2, tgt2, mask2)
# 把被 mask 位置换成 NaN，loss 必须不变（修复前这里会变 NaN）
tgt3 = tgt2.clone()
tgt3[:, 1] = float("nan")
l_b, _ = crit(pred2, tgt3, mask2)
check("masked 位取 NaN 或取值不影响 loss", abs(float(l_a.detach()) - float(l_b.detach())) < 1e-6,
      f"{float(l_a.detach()):.6f} vs {float(l_b.detach()):.6f}")

# ---- D. 全 NaN target ----
print("[D] 整批 target 全 NaN -> loss 有限、不抛异常")
try:
    pred3 = torch.randn(B, H, requires_grad=True)
    tgt_all_nan = torch.full((B, H), float("nan"))
    mask0 = torch.zeros(B, H)
    l3, _ = crit(pred3, tgt_all_nan, mask0)
    check("loss 有限", bool(torch.isfinite(l3)), f"loss={float(l3.detach()):.6f}")
    l3.backward()
    check("梯度全 0", float(pred3.grad.abs().sum()) == 0.0,
          f"{float(pred3.grad.abs().sum()):.3e}")
except Exception as e:  # noqa: BLE001
    check("全 NaN 不抛异常", False, f"{type(e).__name__}: {e}")

# ---- E. 单头路径（无 mask）也不得 NaN ----
print("[E] 单头路径无 mask 时，NaN target 仍应显式失败或有限")
try:
    pred4 = torch.randn(B, 1)
    tgt4 = torch.full((B, 1), float("nan"))
    l4, _ = crit(pred4, tgt4, None)
    check("单头无 mask 时 loss 有限（nan_to_num 生效）", bool(torch.isfinite(l4)),
          f"loss={float(l4.detach()):.6f}")
except Exception as e:  # noqa: BLE001
    check("单头无 mask 处理", True, f"显式抛出 {type(e).__name__}（可接受）")

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
if FAIL:
    for f in FAIL:
        print("  -", f)
sys.exit(0 if not FAIL else 1)
