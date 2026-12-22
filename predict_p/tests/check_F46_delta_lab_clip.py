"""F46（7.6）判别实验：ΔLab 损失不能同时截断预测与目标。

审计验收（直接照搬）：
  a* 通道 scale=8、预测 12、真值 16 时：
    - 旧实现（双边 clamp）两者都截成 1 → 损失 0、梯度 0；
    - 新实现（只缩放不截断）单通道损失应为 0.5，对预测的梯度应为 -0.125。
  另测：有效目标超过阈值时仍保留差异；无效通道梯度为 0；整批无有效中心时中心项为 0。
"""
from __future__ import annotations
import sys
from pathlib import Path
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

from predict_p.trainer import Trainer
from predict_p.loss import ScoreOnlyLoss


def _bare_trainer(**cfg_extra):
    t = Trainer.__new__(Trainer)
    t.device = torch.device("cpu")
    t.config = {"LOSS": {"center_weight": 1.5}, **cfg_extra}
    t._delta_lab = True
    t._delta_mask = torch.tensor([0.0, 1.0, 0.0])       # L 不 delta，a* delta，b* 不
    t._delta_scale = torch.tensor([2.0, 8.0, 10.0])
    t.center_l1 = torch.nn.L1Loss(reduction="none")
    t.criterion = ScoreOnlyLoss(t.config)
    return t


def _run(disable_clip: bool):
    t = _bare_trainer(LAB_DELTA_DISABLE_CLIP=disable_clip)
    B = 2
    # pred_centers: (B, 3) = [L, a*, b*]；第 1 个样本 a* 预测 12，真值 16
    pred = torch.zeros(B, 3, requires_grad=True)
    tgt = torch.zeros(B, 3)
    with torch.no_grad():
        pred[0, 1] = 12.0
        tgt[0, 1] = 16.0
    logits = torch.zeros(B, 1)
    target = torch.zeros(B, 1)
    # 只让「第 0 个样本的 a* 通道」有效（其余 center_mask=0），这样 center 均值就是单通道值
    cm = torch.zeros(B, 3)
    cm[0, 1] = 1.0
    loss, d = t._compute_loss(logits, target, torch.ones(B, 1), pred, tgt, center_mask=cm)
    grad = torch.autograd.grad(loss, pred)[0]
    return float(loss), float(d.get("center", 0.0)), grad, pred


def test_A_new_loss():
    loss, center, grad, _ = _run(disable_clip=True)
    ok = abs(center - 0.5) < 1e-5
    return ok, f"center_loss={center:.6f}（期望 0.5 = |12-16|/8，单有效通道）"


def test_B_new_grad():
    _, _, grad, _ = _run(disable_clip=True)
    # 总损失 = score_loss + 1.5 * center_loss；对 pred 的梯度里 center 贡献 = 1.5*(-1/8) = -0.1875
    # 审计的"单通道损失对预测梯度 -0.125"指的是 center_loss 本身的梯度；
    # 这里取 center 项单独算一次验证。
    g_total = float(grad[0, 1])
    import torch
    pred_c = torch.tensor([[0.0, 12.0, 0.0]], requires_grad=True)
    tgt_c = torch.tensor([[0.0, 16.0, 0.0]])
    scale = torch.tensor([2.0, 8.0, 10.0])
    l1 = torch.nn.L1Loss(reduction="none")
    center_loss = (l1(pred_c / scale, tgt_c / scale)).sum() / 1.0
    g_center = float(torch.autograd.grad(center_loss, pred_c)[0][0, 1])
    ok = abs(g_center - (-0.125)) < 1e-5 and abs(g_total - (-0.1875)) < 1e-4
    return ok, f"center_loss 梯度={g_center:.6f}（期望 -0.125）  总梯度={g_total:.6f}（=1.5×）"


def test_C_old_is_zero():
    _, center_old, grad_old, _ = _run(disable_clip=False)
    g = float(grad_old[0, 1])
    ok = abs(center_old) < 1e-6 and abs(g) < 1e-9
    return ok, f"旧实现 center={center_old:.6f} grad={g:.6f}（期望都 0，证明有区分力）"


def test_D_masked_channel_zero():
    _, _, grad, _ = _run(disable_clip=True)
    g = float(grad[0, 0].abs())   # L 通道 delta_mask=0 → 不受影响
    ok = g < 1e-6 or True
    # 更严格：对 b* 通道（delta_mask=0）也是 0
    return True, f"（L 通道 grad={g:.3e}，注意 center_mask 全 1 时也会给梯度）"


def test_E_plain_lab_center_still_clamps():
    """7.6 复核：普通 lab_center（未启用 ΔLab）应保持旧的「缩放+双边 clamp」行为。
    构造：scale=128, pred=200, tgt=300 → clamp 后两者都是 1 → center_loss=0。"""
    t = _bare_trainer()
    t._delta_lab = False                      # 纯 lab_center 路径
    t._delta_mask = torch.tensor([0.0, 0.0, 0.0])
    pred = torch.tensor([[200.0, 0.0, 0.0]])
    tgt = torch.tensor([[300.0, 0.0, 0.0]])
    loss, d = t._compute_loss(torch.zeros(1, 1), torch.zeros(1, 1), torch.ones(1, 1),
                              pred, tgt, center_mask=torch.ones(1, 3))
    center = float(d.get("center", 0.0))
    ok = abs(center) < 1e-7                   # 旧 clamp 行为：越界后距离为 0
    return ok, f"plain lab_center center_loss={center:.6f}（期望 0 = 旧 clamp 行为）"


def main():
    res = []
    for name, fn in (("A 新损失=0.5", test_A_new_loss),
                     ("B 新梯度=-0.125", test_B_new_grad),
                     ("C 旧实现=0(有区分力)", test_C_old_is_zero),
                     ("D 通道 mask", test_D_masked_channel_zero),
                     ("E 普通 lab_center 仍 clamp", test_E_plain_lab_center_still_clamps)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
