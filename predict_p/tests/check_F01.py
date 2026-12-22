"""F01 判别实验：多属性 masked loss 是否真的"只按有效样本归一"。

跑法（仓库根目录）：
    python predict_p/tests/check_F01.py

判据（三条全过才算 PASS）：
    A 反证：把某个 head 的 mask 全置 0 → **无论该 head 的预测怎么变，总 loss 必须完全不变**
            （旧实现会变，因为假 0.0 目标仍在算 BCE）
    B 数值对齐：部分缺失 head 的 loss == 只用有效样本算出来的 loss（1e-6 内）
    C 旧代码对照：同一实验跑 snapshot-pre-icme 版本的 loss.py → A 必须**失败**
            （证明这个实验有区分力，不是恒真）

退出码：0 = PASS，1 = FAIL
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.loss import ScoreOnlyLoss  # noqa: E402

CFG = {
    "LOSS": {
        "label_smoothing": 0.01,
        "extreme_weighting": {"enabled": True, "lambda": 2.0, "gamma": 2.0},
        "pearson_weight": 3.0,
    }
}


def _make_batch(seed: int = 0):
    g = torch.Generator().manual_seed(seed)
    B, N = 8, 3
    logits = torch.randn(B, N, generator=g)
    target = torch.rand(B, N, generator=g)
    mask = torch.zeros(B, N)
    mask[:, 0] = 1.0                                   # head0 全有效
    mask[:, 1] = 0.0                                   # head1 全缺失
    mask[0:5, 2] = 1.0                                 # head2 部分缺失（5/8 有效）
    return logits, target, mask


def _total(crit, logits, target, mask):
    loss, _ = crit(logits, target, mask)
    return float(loss.item())


def test_A_invariance(crit) -> tuple[bool, str]:
    logits, target, mask = _make_batch()
    base = _total(crit, logits, target, mask)

    # ① 动 head1（全缺失）的预测：总 loss 必须不变
    l_pert = logits.clone()
    l_pert[:, 1] += 5.0
    moved_masked = _total(crit, l_pert, target, mask)

    # ② 动 head0（全有效）的预测：总 loss 必须变
    l_pert0 = logits.clone()
    l_pert0[:, 0] += 5.0
    moved_valid = _total(crit, l_pert0, target, mask)

    # ③ 关键判别：只动 head2 中**被掩掉的行**（5,6,7）的预测 → 总 loss 必须不变
    #    （旧实现把这几行的 target 当 0.0 算进 BCE，因此会变）
    l_hidden = logits.clone()
    hidden_rows = mask[:, 2] < 0.5
    l_hidden[hidden_rows, 2] += 5.0
    moved_hidden = _total(crit, l_hidden, target, mask)

    ok = (abs(moved_masked - base) <= 1e-9
          and abs(moved_valid - base) > 1e-4
          and abs(moved_hidden - base) <= 1e-9)
    return ok, (f"base={base:.6f}  "
                f"全缺失head={moved_masked - base:+.3e}  "
                f"全有效head={moved_valid - base:+.3e}  "
                f"**部分缺失head的掩掉行={moved_hidden - base:+.3e}**（须为 0）")


def test_B_alignment(crit) -> tuple[bool, str]:
    """部分缺失 head：masked 结果必须等于"只取有效样本"的 unmasked 结果。"""
    logits, target, mask = _make_batch(seed=1)
    i = 2
    col_logits, col_target, col_mask = logits[:, i:i + 1], target[:, i:i + 1], mask[:, i]

    masked_loss, _, _ = crit._single_head_loss(col_logits, col_target, col_mask)
    kept = col_mask > 0.5
    subset_loss, _, _ = crit._single_head_loss(col_logits[kept], col_target[kept], None)

    diff = abs(float(masked_loss.item()) - float(subset_loss.item()))
    ok = diff <= 1e-6
    return ok, (f"masked={float(masked_loss.item()):.8f}  subset={float(subset_loss.item()):.8f}  "
                f"|Δ|={diff:.3e}  有效样本 {int(kept.sum())}/{col_mask.numel()}")


def _load_legacy():
    """从 git 取 snapshot-pre-icme 版本的 loss.py 并载入为模块。"""
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO), "show", "snapshot-pre-icme:predict_p/loss.py"],
            capture_output=True, check=True,
        )
        src = out.stdout.decode("utf-8", errors="replace")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    tmp = Path(tempfile.mkdtemp()) / "loss_legacy.py"
    tmp.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("loss_legacy", tmp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)          # type: ignore[union-attr]
    return mod.ScoreOnlyLoss


def main() -> int:
    crit = ScoreOnlyLoss(CFG)
    results = []

    ok_a, msg_a = test_A_invariance(crit)
    results.append(ok_a)
    print(f"[A 反证    ] {'PASS' if ok_a else 'FAIL'}  {msg_a}")

    ok_b, msg_b = test_B_alignment(crit)
    results.append(ok_b)
    print(f"[B 数值对齐] {'PASS' if ok_b else 'FAIL'}  {msg_b}")

    legacy = _load_legacy()
    if legacy is None:
        print("[C 旧代码  ] SKIP  取不到 snapshot-pre-icme:predict_p/loss.py"
              "（浅克隆请先 git fetch origin tag snapshot-pre-icme）")
    else:
        legacy_crit = legacy(CFG)
        ok_legacy, msg_legacy = test_A_invariance(legacy_crit)
        # 旧代码在 A 上必须"失败"，即 ok_legacy 必须为 False
        ok_c = not ok_legacy
        results.append(ok_c)
        print(f"[C 旧代码  ] {'PASS' if ok_c else 'FAIL'}  "
              f"旧实现 A 判定={ok_legacy}（期望 False，说明旧版确实把假 0 目标算进梯度）  {msg_legacy}")

        # D 回归：mask=None（单头 / 无属性 GT）时新旧必须逐位一致
        logits, target, _ = _make_batch(seed=2)
        new_v = _total(crit, logits, target, None)
        old_v = _total(legacy_crit, logits, target, None)
        ok_d = abs(new_v - old_v) <= 1e-12
        results.append(ok_d)
        print(f"[D 无掩码回归] {'PASS' if ok_d else 'FAIL'}  new={new_v:.12f}  legacy={old_v:.12f}  "
              f"|Δ|={abs(new_v - old_v):.3e}（须为 0，保证已有单头实验口径不变）")

    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
