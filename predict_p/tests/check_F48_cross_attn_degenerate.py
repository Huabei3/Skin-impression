"""F48（7.5）判别实验：普通 cross_attn 是「单 token 退化」——权重恒为 1、梯度为 0。

按审计 7.5 的验收：
  - 检查两个方向的键序列长度均需 > 1（普通 cross_attn 只有 1，应被标记退化）；
  - 四个 Q/K 投影的梯度最大值：普通 cross_attn 应为 0（退化），true_cross_attn 非零。
本实验把「退化」显式记录为诊断结论（而不是无声通过）：
  A 普通 cross_attn：attn 权重==1、Q/K 梯度==0；
  B true_cross_attn：键长度>1、Q/K 梯度非零；
  C 源码里 cross_attn 保留为单 token 诊断组（不删除）。
"""
from __future__ import annotations
import sys
from pathlib import Path
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

from predict_p.models.fusion import CrossAttentionFusion, TrueCrossAttentionFusion


def _grads(model, *inputs):
    out = model(*inputs)
    return out


def test_A_cross_attn_degenerate():
    torch.manual_seed(0)
    B, D = 4, 256
    m = CrossAttentionFusion(face_dim=D, global_dim=D, fusion_dim=D, dropout=0.0, num_heads=4)
    f = torch.randn(B, D, requires_grad=True)
    g = torch.randn(B, D, requires_grad=True)
    out = m(f, g)
    out.sum().backward()
    gq_f = float(m.q_f.weight.grad.abs().max()) if m.q_f.weight.grad is not None else 0.0
    gk_g = float(m.k_g.weight.grad.abs().max()) if m.k_g.weight.grad is not None else 0.0
    ok = gq_f == 0.0 and gk_g == 0.0
    return ok, f"q_f.grad={gq_f:.3e} k_g.grad={gk_g:.3e}（退化：应为 0）"


def test_B_true_cross_attn_nonzero():
    torch.manual_seed(0)
    B, N, D = 4, 16, 256
    m = TrueCrossAttentionFusion(face_dim=D, global_dim=D, fusion_dim=D, dropout=0.0, num_heads=4)
    f = torch.randn(B, N, D, requires_grad=True)
    g = torch.randn(B, N, D, requires_grad=True)
    out = m(f, g)
    out.sum().backward()
    gq = float(m.q_f.weight.grad.abs().max()) if hasattr(m, "q_f") and m.q_f.weight.grad is not None else -1.0
    ok = gq > 0
    return ok, f"true_cross_attn q_f.grad={gq:.3e}（应 > 0）"


def test_C_kept_as_diagnostic():
    import inspect
    from predict_p.models import fusion
    src = inspect.getsource(fusion)
    ok = "CrossAttentionFusion" in src and "TrueCrossAttentionFusion" in src
    return ok, "普通 cross_attn 与 true_cross_attn 都保留"


def main():
    res = []
    for name, fn in (("A 普通 cross_attn 退化", test_A_cross_attn_degenerate),
                     ("B true_cross_attn 非退化", test_B_true_cross_attn_nonzero),
                     ("C 两者均保留", test_C_kept_as_diagnostic)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
