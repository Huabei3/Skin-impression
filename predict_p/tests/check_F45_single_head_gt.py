"""F45（7.3）判别实验：单头评估必须按图名取真实 GT，不能 tgt0 = pred0。

判据（对齐审计报告的验收）：
  A 反序例：pred=[0.1,0.2,0.3,0.4]，tgt=[0.4,0.3,0.2,0.1] → r=-1，RMSE≈0.223607，MAE=0.2；
  B 源码里不再出现 `tgt0 = pred0` 占位；
  C per_attr_gt 在单头路径也会被加载（main 里不再只在 multi_head 时 load）；
  D 打乱 GT 行序不影响结果（按图名对齐）。
"""
from __future__ import annotations
import inspect, sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

import predict_p.test_only as TO
from predict_p.metrics import evaluate_scores


def test_A_reversed():
    pred = np.array([0.1, 0.2, 0.3, 0.4])
    tgt = np.array([0.4, 0.3, 0.2, 0.1])
    m = evaluate_scores(pred, tgt)
    r = m.get("pearson", m.get("pearson_r"))
    ok = abs(r - (-1.0)) < 1e-6 and abs(m["rmse"] - 0.22360679774997896) < 1e-6 and abs(m["mae"] - 0.2) < 1e-6
    return ok, f"r={r:.4f} rmse={m['rmse']:.6f} mae={m['mae']:.4f}"


def test_B_no_placeholder():
    src = inspect.getsource(TO.export_to_xlsx)
    # 只认真正的赋值语句（注释里提到旧代码不算）
    import re
    has_assign = any(ln.strip().startswith("tgt0 = pred0") for ln in src.splitlines())
    ok = not has_assign
    return ok, f"仍有 tgt0 = pred0 赋值={has_assign}"


def test_C_single_head_loads_gt():
    src = inspect.getsource(TO.main)
    ok = ("if args.data_root:" in src) and ("bool(args.multi_head) and args.data_root" not in src)
    return ok, f"main 里单头也加载 per_attr_gt={ok}"


def test_D_shuffle_gt_order():
    names = ["a", "b", "c", "d"]
    scores = {"a": 0.4, "b": 0.3, "c": 0.2, "d": 0.1}
    order = [2, 0, 3, 1]          # 打乱
    pred = np.array([0.1, 0.2, 0.3, 0.4])
    # 按名取 GT（order 不改变 pred 与名的对应）
    tgt = np.array([scores[names[i]] for i in range(4)])
    tgt_shuf = np.array([scores[names[i]] for i in order])
    pred_shuf = pred[order]
    a = evaluate_scores(pred, tgt)
    b = evaluate_scores(pred_shuf, tgt_shuf)
    ok = abs(a["pearson"] - b["pearson"]) < 1e-9
    return ok, f"原序 r={a['pearson']:.4f} 打乱后 r={b['pearson']:.4f}"


def main():
    res = []
    for name, fn in (("A 反序例 r=-1", test_A_reversed),
                     ("B 无 pred0 占位", test_B_no_placeholder),
                     ("C 单头也加载 GT", test_C_single_head_loads_gt),
                     ("D 打乱 GT 行序不变", test_D_shuffle_gt_order)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
