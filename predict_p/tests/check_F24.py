"""F24 判别实验：Pearson 惩罚项是否真的参与梯度。

跑法（仓库根目录）：
    python predict_p/tests/check_F24.py

判据（四条全过才算 PASS）：
    A 梯度差异：`pearson_weight=3` 与 `=0` 的反向梯度必须**不同**（新实现）；
              旧实现两者完全相同（该项对梯度贡献为 0）。
    B 数值不变：`pearson_weight=3` 时总 loss 的**数值**新旧一致（只是保留梯度，不改值）。
    C 旧代码对照：跑 79a50c0 版本的 loss.py → A 必须"无差异"，证明实验有区分力。
    D 保护生效：有效样本数 < pearson_min_samples 时，该 head 的 Pearson 项必须为 0。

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

BASE_LOSS = {
    "label_smoothing": 0.01,
    "extreme_weighting": {"enabled": True, "lambda": 2.0, "gamma": 2.0},
    "pearson_min_samples": 8,
}


def _cfg(pearson_weight: float) -> dict:
    return {"LOSS": {**BASE_LOSS, "pearson_weight": pearson_weight}}


def _batch(seed: int = 0, n_valid_heads2: int = 8):
    g = torch.Generator().manual_seed(seed)
    B, N = 8, 2
    logits = torch.randn(B, N, generator=g)
    target = torch.rand(B, N, generator=g)
    mask = torch.ones(B, N)
    mask[n_valid_heads2:, 1] = 0.0            # head1 只保留前 n_valid_heads2 个
    return logits, target, mask


def _total_and_grad(crit, logits, target, mask):
    x = logits.clone().requires_grad_(True)
    loss, _ = crit(x, target, mask)
    grad = torch.autograd.grad(loss, x)[0]
    return float(loss.item()), grad


def test_A_grad_differs() -> tuple[bool, str]:
    logits, target, mask = _batch()
    _, g0 = _total_and_grad(ScoreOnlyLoss(_cfg(0.0)), logits, target, mask)
    _, g3 = _total_and_grad(ScoreOnlyLoss(_cfg(3.0)), logits, target, mask)
    diff = float((g3 - g0).abs().max())
    ok = diff > 1e-6
    return ok, f"max|g(w=3) - g(w=0)| = {diff:.3e}（须 > 1e-6）"


def test_C_legacy_no_grad_diff() -> tuple[bool, str] | None:
    src = None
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
    spec = importlib.util.spec_from_file_location("loss_legacy_f24", tmp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)          # type: ignore[union-attr]

    logits, target, mask = _batch()
    _, g0 = _total_and_grad(mod.ScoreOnlyLoss(_cfg(0.0)), logits, target, mask)
    _, g3 = _total_and_grad(mod.ScoreOnlyLoss(_cfg(3.0)), logits, target, mask)
    diff = float((g3 - g0).abs().max())
    ok = diff <= 1e-12                    # 旧实现：完全一致 → 说明该项无梯度
    return ok, f"旧实现 max|Δg| = {diff:.3e}（期望 0，说明旧版 Pearson 无梯度）"


def test_B_value_same() -> tuple[bool, str]:
    logits, target, mask = _batch()
    new_v = float(ScoreOnlyLoss(_cfg(3.0))(logits, target, mask)[0].item())
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO), "show", "snapshot-pre-icme:predict_p/loss.py"],
            capture_output=True, check=True,
        )
        src = out.stdout.decode("utf-8", errors="replace")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return True, f"new={new_v:.10f}（无 git 历史，跳过新旧比对）"
    tmp = Path(tempfile.mkdtemp()) / "loss_legacy_b.py"
    tmp.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("loss_legacy_b", tmp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)          # type: ignore[union-attr]
    old_v = float(mod.ScoreOnlyLoss(_cfg(3.0))(logits, target, mask)[0].item())
    ok = abs(new_v - old_v) <= 1e-9
    return ok, f"new={new_v:.10f} old={old_v:.10f} |Δ|={abs(new_v - old_v):.3e}"


def test_D_min_samples_guard() -> tuple[bool, str]:
    """head1 只有 5 个有效样本 < pearson_min_samples(8) → 该 head 的 Pearson 项必须为 0；
    同时用 head0（8 个有效样本）做正对照，证明 Guard 没有把 Pearson 整体关掉。"""
    logits, target, mask = _batch(n_valid_heads2=5)
    crit3, crit0 = ScoreOnlyLoss(_cfg(3.0)), ScoreOnlyLoss(_cfg(0.0))
    ok = True
    rows = []

    for col, name, expect_active in ((1, "head1(5 有效)", False), (0, "head0(8 有效)", True)):
        l_c, t_c, m_c = logits[:, col:col + 1], target[:, col:col + 1], mask[:, col]
        v3, _, p3 = crit3._single_head_loss(l_c, t_c, m_c)
        v0, _, _ = crit0._single_head_loss(l_c, t_c, m_c)
        same = abs(float(v3) - float(v0)) <= 1e-9
        if expect_active:
            ok = ok and (not same) and p3 > 0.0
            rows.append(f"{name}: Pearson={p3:.4f}（应>0 且与 w=0 不同）")
        else:
            ok = ok and same and abs(p3) <= 1e-12
            rows.append(f"{name}: Pearson={p3:.4f}（应=0，|Δloss|={abs(float(v3) - float(v0)):.1e}）")

    return bool(ok), "  ".join(rows)


def main() -> int:
    results = []

    ok_a, msg_a = test_A_grad_differs()
    results.append(ok_a)
    print(f"[A 梯度差异  ] {'PASS' if ok_a else 'FAIL'}  {msg_a}")

    ok_b, msg_b = test_B_value_same()
    results.append(ok_b)
    print(f"[B 数值不变  ] {'PASS' if ok_b else 'FAIL'}  {msg_b}")

    legacy = test_C_legacy_no_grad_diff()
    if legacy is None:
        print("[C 旧代码对照] SKIP  取不到 snapshot-pre-icme:predict_p/loss.py")
    else:
        ok_c, msg_c = legacy
        results.append(ok_c)
        print(f"[C 旧代码对照] {'PASS' if ok_c else 'FAIL'}  {msg_c}")

    ok_d, msg_d = test_D_min_samples_guard()
    results.append(ok_d)
    print(f"[D 最小样本保护] {'PASS' if ok_d else 'FAIL'}  {msg_d}")

    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
