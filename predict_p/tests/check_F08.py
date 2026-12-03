"""F08 判别实验：多属性 GT 缺失时必须"报错"而不是"静默退化为单标签"。

跑法（仓库根目录）：
    python predict_p/tests/check_F08.py

判据：
    A loss 层：pred 3 头 + target 1 列 → 默认抛 RuntimeError（不再 expand）。
    B 逃生口：ALLOW_SHARED_TARGET=True → 允许 expand，且 loss 有限。
    C 正常路径：(B,3) target 不报错。
    D dataset 层：声明了属性名却没有属性 GT → `_guard_attribute_gt` 抛 RuntimeError。
    E 不误伤：单头（target 1 列 + pred 1 列）不受影响。
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

from predict_p.data.dataset import FacialPreferenceDataset  # noqa: E402
from predict_p.loss import ScoreOnlyLoss  # noqa: E402

CFG = {"LOSS": {"label_smoothing": 0.01, "pearson_weight": 3.0, "pearson_min_samples": 8}}


def test_A_raises() -> tuple[bool, str]:
    crit = ScoreOnlyLoss(CFG)
    logits = torch.randn(8, 3)
    target = torch.rand(8, 1)
    try:
        crit(logits, target)
        return False, "未抛异常（期望 RuntimeError）"
    except RuntimeError as e:
        return ("多属性 GT 没有生效" in str(e)), f"RuntimeError: {str(e)[:50]}…"


def test_B_escape_hatch() -> tuple[bool, str]:
    crit = ScoreOnlyLoss({**CFG, "ALLOW_SHARED_TARGET": True})
    loss, d = crit(torch.randn(8, 3), torch.rand(8, 1))
    ok = bool(torch.isfinite(loss))
    return ok, f"ALLOW_SHARED_TARGET=True → loss={float(loss):.6f} 有限={ok}"


def test_C_normal() -> tuple[bool, str]:
    crit = ScoreOnlyLoss(CFG)
    loss, _ = crit(torch.randn(8, 3), torch.rand(8, 3))
    return bool(torch.isfinite(loss)), f"(B,3) target → loss={float(loss):.6f}"


def test_D_dataset_guard() -> tuple[bool, str]:
    obj = FacialPreferenceDataset.__new__(FacialPreferenceDataset)
    obj._attr_names = ["01Preference", "02Attractiveness"]
    obj._attr_score = {}
    try:
        obj._guard_attribute_gt(None)
        return False, "未抛异常（期望 RuntimeError）"
    except RuntimeError as e:
        ok = "attribute_gt_dir 为空" in str(e)
        return ok, f"RuntimeError 含原因={ok}"


def test_E_single_head_ok() -> tuple[bool, str]:
    crit = ScoreOnlyLoss(CFG)
    loss, _ = crit(torch.randn(8, 1), torch.rand(8, 1))
    return bool(torch.isfinite(loss)), f"单头 → loss={float(loss):.6f}（不应报错）"


def main() -> int:
    results = []
    for name, fn in (("A loss 报错", test_A_raises),
                     ("B 逃生口", test_B_escape_hatch),
                     ("C 正常路径", test_C_normal),
                     ("D dataset 守卫", test_D_dataset_guard),
                     ("E 不误伤单头", test_E_single_head_ok)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
