"""F09 判别实验：--nan-handling 的三种模式必须真的不同（此前是死参数）。

跑法（仓库根目录）：
    python predict_p/tests/check_F09.py

判据：
    A loss_mask：缺失处 score=0.0、mask=0.0（与历史行为一致）。
    B fallback_0.5：缺失处 score=0.5、mask=1.0。
    C skip_sample：任一属性缺失 → 返回 skip=True。
    D 完整性：三种模式对"属性齐全"的样本给出相同 score / mask=1。
    E 参数生效：train.py 的 --nan-handling 默认值为 loss_mask（保持历史行为），
               且 config 里的值来自该参数（不是常量）。
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

import predict_p.train as T  # noqa: E402
from predict_p.data.dataset import FacialPreferenceDataset  # noqa: E402

ATTRS = ["A", "B", "C"]


def _ds(mode: str, score_map: dict) -> FacialPreferenceDataset:
    obj = FacialPreferenceDataset.__new__(FacialPreferenceDataset)
    obj._attr_names = list(ATTRS)
    obj._attr_score = score_map
    obj.nan_handling = mode
    return obj


FULL = {"img1": {"A": 0.2, "B": 0.5, "C": 0.9}}
PART = {"img2": {"A": 0.2, "B": 0.5}}          # C 缺失


def test_A_loss_mask() -> tuple[bool, str]:
    ds = _ds("loss_mask", PART)
    s, m, skip = ds._build_attr_targets("img2")
    ok = (not skip) and s == (0.2, 0.5, 0.0) and m == (1.0, 1.0, 0.0)
    return ok, f"scores={s} mask={m} skip={skip}"


def test_B_fallback() -> tuple[bool, str]:
    ds = _ds("fallback_0.5", PART)
    s, m, skip = ds._build_attr_targets("img2")
    ok = (not skip) and s == (0.2, 0.5, 0.5) and m == (1.0, 1.0, 1.0)
    return ok, f"scores={s} mask={m} skip={skip}"


def test_C_skip() -> tuple[bool, str]:
    ds = _ds("skip_sample", PART)
    s, m, skip = ds._build_attr_targets("img2")
    ok = skip and s is None and m is None
    return ok, f"skip={skip}（期望 True）"


def test_D_full_sample_same() -> tuple[bool, str]:
    rows = []
    for mode in ("loss_mask", "fallback_0.5", "skip_sample"):
        s, m, skip = _ds(mode, FULL)._build_attr_targets("img1")
        rows.append((mode, s, m, skip))
    ok = all((r[1] == (0.2, 0.5, 0.9) and r[2] == (1.0, 1.0, 1.0) and not r[3]) for r in rows)
    return ok, "  ".join(f"{r[0]}→{r[1]}" for r in rows)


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
    for name, fn in (("A loss_mask", test_A_loss_mask),
                     ("B fallback_0.5", test_B_fallback),
                     ("C skip_sample", test_C_skip),
                     ("D 完整样本不变", test_D_full_sample_same),
                     ("E 参数真生效", test_E_param_wired)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
