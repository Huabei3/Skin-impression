"""F29 判别实验：mask 只按「头 × 样本」生效，不再有 batch 级静默退化。

判据：
  1. 某头整批全 0 → 该头不贡献 loss，其余头正常贡献
  2. 整批 mask 全 0 → loss 有限（不为 NaN）、不报错、梯度为 0
  3. 旧 bug 复现：mask.any() 为 False 时不得退回无掩码路径
"""
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from predict_p.loss import ScoreOnlyLoss  # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


cfg = {"LOSS": {"label_smoothing": 0.01,
                "extreme_weighting": {"enabled": True, "lambda": 2.0, "gamma": 2.0},
                "pearson_weight": 3.0}}
crit = ScoreOnlyLoss(cfg)

B, H = 8, 3
torch.manual_seed(0)

print("=" * 60)
print("F29")
print("=" * 60)

# ---- 1. 某头整批全 0 ----
print("[1] head 2 整批 mask=0 -> 跳过该头，head 0/1 正常")
pred = torch.randn(B, H, requires_grad=True)
tgt = torch.rand(B, H)
mask = torch.ones(B, H)
mask[:, 2] = 0.0
loss, info = crit(pred, tgt, mask)
loss.backward()
g2 = float(pred.grad[:, 2].abs().sum())
g0 = float(pred.grad[:, 0].abs().sum())
check("loss is finite", torch.isfinite(loss).item(), f"loss={float(loss):.4f}")
check("dead head gradient == 0", g2 == 0.0, f"|grad|={g2:.3e}")
check("live head gradient > 0", g0 > 0.0, f"|grad|={g0:.3e}")

# 只留 head0+head1 的参照：应当与 head2 全 0 时完全一致
pred_b = pred.detach().clone().requires_grad_(True)
mask_b = mask[:, :2].clone()
loss_b, _ = crit(pred_b[:, :2], tgt[:, :2], mask_b)
check("loss equals 2-head reference", abs(float(loss) - float(loss_b)) < 1e-6,
      f"{float(loss):.6f} vs {float(loss_b):.6f}")

# ---- 2. 整批 mask 全 0 ----
print("[2] 整批 mask 全 0 -> loss 有限、不报错、梯度为 0")
pred2 = torch.randn(B, H, requires_grad=True)
mask0 = torch.zeros(B, H)
try:
    loss2, _ = crit(pred2, tgt, mask0)
    finite = bool(torch.isfinite(loss2).item())
    loss2.backward()
    gal = float(pred2.grad.abs().sum())
    check("loss finite (not NaN)", finite, f"loss={float(loss2):.6f}")
    check("gradient all zero", gal == 0.0, f"|grad|={gal:.3e}")
except Exception as e:  # noqa: BLE001
    check("all-zero mask handled without exception", False, f"{type(e).__name__}: {e}")

# ---- 3. 旧 bug 复现检查：mask.any() 为 False 时不得退回无掩码 ----
print("[3] 回归：mask.any()==False 时不能退回无掩码路径")
# 构造一个"如果退回无掩码，loss 会明显不同"的场景：
_pred = torch.full((4, 2), 0.0, requires_grad=True)   # sigmoid=0.5
_tgt = torch.zeros(4, 2)                              # 缺失位占位 0.0
_m = torch.zeros(4, 2)
l_masked, _ = crit(_pred, _tgt, _m)
# 无掩码路径的参照值（相当于旧 bug 的行为）
l_unmasked, _ = crit(_pred, _tgt, None)
check("masked != unmasked (bug would make them equal)", abs(float(l_masked) - float(l_unmasked)) > 1e-3,
      f"masked={float(l_masked):.4f} unmasked={float(l_unmasked):.4f}")
check("masked loss == 0", abs(float(l_masked)) < 1e-6, f"{float(l_masked):.3e}")

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
sys.exit(0 if not FAIL else 1)
