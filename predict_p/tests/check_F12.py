"""F12 判别实验：evaluate_scores 必须给出 SRCC（Spearman），且与解析解一致。

跑法（仓库根目录）：
    python predict_p/tests/check_F12.py

判据：
    A 键存在：返回 dict 必须含 `spearman` 与 `spearman_r`。
    B 数值正确：对 3 组已知数据（含并列）与手算/解析值一致（1e-9）。
    C 与 Pearson 区分：单调非线性变换下 SRCC 保持、PLCC 下降 ——
      证明 SRCC 不是把 Pearson 复制一遍。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.metrics import evaluate_scores  # noqa: E402


def _spearman_ref(x: np.ndarray, y: np.ndarray) -> float:
    try:
        from scipy.stats import spearmanr
        return float(spearmanr(x, y).correlation)
    except Exception:  # noqa: BLE001
        rx = np.argsort(np.argsort(x)).astype(float)
        ry = np.argsort(np.argsort(y)).astype(float)
        return float(np.corrcoef(rx, ry)[0, 1])


def test_A_keys() -> tuple[bool, str]:
    m = evaluate_scores(np.array([0.1, 0.5, 0.9]), np.array([0.2, 0.4, 0.8]))
    ok = ("spearman" in m) and ("spearman_r" in m)
    return ok, f"keys 含 spearman/spearman_r = {ok}"


def test_B_values() -> tuple[bool, str]:
    cases = [
        (np.array([0.1, 0.5, 0.9, 0.3]), np.array([0.2, 0.4, 0.8, 0.1])),
        (np.array([1, 2, 3, 4, 5], dtype=float), np.array([2, 1, 4, 3, 5], dtype=float)),
        (np.array([0.5, 0.5, 0.9, 0.1]), np.array([0.3, 0.3, 0.9, 0.0])),   # 含并列
    ]
    ok, rows = True, []
    for x, y in cases:
        got = evaluate_scores(x, y)["spearman"]
        ref = _spearman_ref(x, y)
        diff = abs(got - ref)
        ok = ok and diff <= 1e-9
        rows.append(f"{got:.6f} vs {ref:.6f}")
    return ok, " | ".join(rows)


def test_C_not_pearson() -> tuple[bool, str]:
    rng = np.random.default_rng(0)
    y = rng.random(200)
    x = np.exp(4.0 * y)                       # 单调非线性
    m = evaluate_scores(x, y)
    ok = (abs(m["spearman"] - 1.0) < 1e-9) and (m["pearson_r"] < 0.95)
    return ok, f"SRCC={m['spearman']:.6f}（应=1）  PLCC={m['pearson_r']:.4f}（应<0.95）"


def main() -> int:
    results = []
    for name, fn in (("A 键存在", test_A_keys), ("B 数值正确", test_B_values), ("C 非 Pearson", test_C_not_pearson)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
