"""F35 判别实验（替代过期的 check_F09）：F28 之后 nan_handling 只剩 loss_mask。

历史背景：check_F09 原本验证「--nan-handling 三种模式真的不同」。F28 删掉了
skip_sample / fallback_0.5，所以那个实验必然失败——它验证的东西已经不存在了。
本文件改写成「F28 / F36 之后应当长什么样」的回归实验。

判据：
  A 参数：train.py 的 --nan-handling 只有 loss_mask
  B 旧模式：skip_sample / fallback_0.5 不再有任何特殊行为（与 loss_mask 一致）
  C 部分缺失：score 有效位为真值、缺失位为 NaN；mask=(1,1,0)；样本不丢
  D 完整样本：score 与原值一致，mask 全 1
  E 参数真生效：default / config 透传 / dataset 消费 三处都在
"""
from __future__ import annotations

import ast
import inspect
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

import predict_p.train as T  # noqa: E402
from predict_p.data.dataset import FacialPreferenceDataset  # noqa: E402

ATTRS = ["A", "B", "C"]
FULL = {"img1": {"A": 0.2, "B": 0.5, "C": 0.9}}
PART = {"img2": {"A": 0.2, "B": 0.5}}          # C 缺失


def _ds(mode: str, score_map: dict) -> FacialPreferenceDataset:
    obj = FacialPreferenceDataset.__new__(FacialPreferenceDataset)
    obj._attr_names = list(ATTRS)
    obj._attr_score = score_map
    obj.nan_handling = mode
    return obj


def test_A_only_loss_mask() -> tuple[bool, str]:
    src = (REPO / "predict_p" / "train.py").read_text(encoding="utf-8")
    i = src.index('"--nan-handling"')
    seg = src[i:i + 700]
    j = seg.index("choices=")
    k = seg.index("]", j)
    choices = ast.literal_eval(seg[j + len("choices="):k + 1])
    return choices == ["loss_mask"], f"choices={choices}"


def test_B_old_modes_inert() -> tuple[bool, str]:
    msgs, ok = [], True
    for bad in ("skip_sample", "fallback_0.5"):
        s, m, skip = _ds(bad, PART)._build_attr_targets("img2")
        good = (not skip) and np.isnan(s[2]) and tuple(m) == (1.0, 1.0, 0.0)
        msgs.append(f"{bad}:{'inert' if good else 'STILL ACTIVE'}")
        ok = ok and good
    return ok, " | ".join(msgs)


def test_C_partial_missing() -> tuple[bool, str]:
    s, m, skip = _ds("loss_mask", PART)._build_attr_targets("img2")
    ok = ((not skip)
          and s[0] == 0.2 and s[1] == 0.5
          and np.isnan(s[2])
          and tuple(m) == (1.0, 1.0, 0.0))
    return ok, f"scores={s} mask={m} skip={skip}（缺失位应为 NaN）"


def test_D_full_sample() -> tuple[bool, str]:
    s, m, skip = _ds("loss_mask", FULL)._build_attr_targets("img1")
    ok = ((not skip) and tuple(s) == (0.2, 0.5, 0.9) and tuple(m) == (1.0, 1.0, 1.0))
    return ok, f"scores={s} mask={m}"


def test_E_param_wired() -> tuple[bool, str]:
    src = inspect.getsource(T.main)
    default_ok = 'default="loss_mask"' in src
    wired_ok = 'config["NAN_HANDLING"] = args.nan_handling' in src
    ds_ok = 'nan_handling=str(config.get("NAN_HANDLING"' in Path(
        REPO / "predict_p" / "data" / "dataset.py").read_text(encoding="utf-8")
    ok = default_ok and wired_ok and ds_ok
    return ok, f"默认值={default_ok} config 透传={wired_ok} dataset 消费={ds_ok}"


def main() -> int:
    results = []
    for name, fn in (("A 只剩 loss_mask", test_A_only_loss_mask),
                     ("B 旧模式失效", test_B_old_modes_inert),
                     ("C 部分缺失→NaN", test_C_partial_missing),
                     ("D 完整样本不变", test_D_full_sample),
                     ("E 参数真生效", test_E_param_wired)):
        try:
            ok, msg = fn()
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"{type(e).__name__}: {e}"
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
