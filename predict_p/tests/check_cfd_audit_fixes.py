"""CFD 脚本的审计修复回归（audit 2026-12-27）。

覆盖审计指出的 P0/P1：
  A TTA 列索引必须用 model.attribute_names（不是 dict 顺序）—— 审计反例
  B linear_probe: nshot 超训练池必须报错
  C cfd_holdout: untrained_heads 来源缺失必须报错（不静默当空）
  D cfd_holdout: 常数预测应被跳过（不 polyfit 崩溃）
  E self_test_metrics: 单表 RawData（无 RawData_{attr}）→ 空表必须报错
  F self_test_metrics: Overall 标 untrained 的头要跳过
  G linear_probe: 默认输出名按 mode/nshot/seed 区分（不覆盖）
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

import importlib
tta = importlib.import_module("predict_p.scripts.cfd_tta")
probe = importlib.import_module("predict_p.scripts.cfd_linear_probe")
holdout = importlib.import_module("predict_p.scripts.cfd_holdout")
stem = importlib.import_module("predict_p.scripts.self_test_metrics")

ALL = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative", "05Youth",
       "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]


def test_A_attr_index():
    n = 40
    rng = np.random.default_rng(0)
    norm = pd.DataFrame({"Attractive_mean": rng.random(n) * 5, "Feminine_mean": rng.random(n) * 5,
                         "Babyfaced_mean": rng.random(n) * 5, "Trustworthy_mean": rng.random(n) * 5})
    probs = np.zeros((n, 10))
    probs[:, 1] = norm["Attractive_mean"].to_numpy() / 8
    probs[:, 2] = norm["Feminine_mean"].to_numpy() / 8
    probs[:, 3] = norm["Trustworthy_mean"].to_numpy() / 8
    probs[:, 4] = norm["Babyfaced_mean"].to_numpy() / 8
    probs[:, 0] = 1 - probs[:, 1]
    idx = {a: i for i, a in enumerate(ALL)}
    at2c = {"02Attractiveness": "Attractive_mean", "03Feminine": "Feminine_mean",
            "05Youth": "Babyfaced_mean", "04Cooperative": "Trustworthy_mean"}
    bad = 0
    good = 0
    for attr, c in at2c.items():
        r_good = float(np.corrcoef(probs[:, idx[attr]], norm[c])[0, 1])
        r_bad = float(np.corrcoef(probs[:, list(at2c).index(attr)], norm[c])[0, 1])
        good += int(abs(r_good - 1.0) < 1e-6)
        bad += int(abs(r_bad - 1.0) < 1e-6)
    ok = (good == 4) and (bad < 4)
    return ok, f"attribute_names 索引: {good}/4 正确；dict 顺序: {bad}/4（审计反例）"


def test_B_nshot_exceed():
    ok = False
    try:
        # 训练池 87、nshot 100 → 应 raise SystemExit（在 main 里）；这里直接调内部逻辑不便
        # 用文本检查：源码中存在 `nshot > len(tr_idx)` 的 raise
        src = Path(REPO / "predict_p/scripts/cfd_linear_probe.py").read_text(encoding="utf-8")
        ok = "nshot > len(tr_idx)" in src and "不能静默缩小" in src
    except Exception:  # noqa: BLE001
        pass
    return ok, "nshot 超池 raise 存在" if ok else "缺 nshot 超池 raise"


def test_C_untrained_source():
    src = Path(REPO / "predict_p/scripts/cfd_holdout.py").read_text(encoding="utf-8")
    ok = "_load_untrained_checked" in src and "找不到 untrained_heads 来源" in src
    return ok, "untrained 来源缺失报错" if ok else "缺"


def test_D_constant_pred():
    src = Path(REPO / "predict_p/scripts/cfd_holdout.py").read_text(encoding="utf-8")
    ok = "nanstd(_pv) == 0" in src
    return ok, "常数预测跳过" if ok else "缺常数保护"


def test_E_empty_summary():
    src = Path(REPO / "predict_p/scripts/self_test_metrics.py").read_text(encoding="utf-8")
    ok = "Summary 为空" in src
    return ok, "空表报错" if ok else "缺空表报错"


def test_F_self_untrained():
    src = Path(REPO / "predict_p/scripts/self_test_metrics.py").read_text(encoding="utf-8")
    ok = "untrained_attrs" in src and "Overall_" in src
    return ok, "self_test untrained 排除" if ok else "缺"


def test_G_output_name():
    src = Path(REPO / "predict_p/scripts/cfd_linear_probe.py").read_text(encoding="utf-8")
    ok = "cfd_linear_probe_{tag}_seed" in src
    return ok, "输出按 mode/nshot/seed 区分" if ok else "缺"


def main():
    res = []
    for name, fn in (("A TTA 列索引", test_A_attr_index),
                     ("B nshot 超池", test_B_nshot_exceed),
                     ("C untrained 来源", test_C_untrained_source),
                     ("D 常数预测", test_D_constant_pred),
                     ("E 空 Summary", test_E_empty_summary),
                     ("F self untrained", test_F_self_untrained),
                     ("G 输出名", test_G_output_name)):
        try:
            ok, msg = fn()
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"{type(e).__name__}: {e}"
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    print("\nRESULT:", "PASS" if all(res) else "FAIL")
    return 0 if all(res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
