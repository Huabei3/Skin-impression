"""F14 判别实验：`--exp-name` 必须早于 `_apply_model_variant_overrides` 生效。

跑法（仓库根目录）：
    python predict_p/tests/check_F14.py

判据：
    A 顺序：train.py 源码里 exp-name 块必须出现在 `_apply_model_variant_overrides(config)` 之前。
    B 效果：给定 OUTPUT_ROOT=<tmp>/myexp + MODEL_VARIANT=v3，最终 OUTPUT_DIR 必须含 myexp
            （旧顺序下 OUTPUT_DIR 会落到 <tmp>/predict_p_v3，丢掉 exp 名）。
"""
from __future__ import annotations

import inspect
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import predict_p.train as T  # noqa: E402


def test_A_order() -> tuple[bool, str]:
    src = inspect.getsource(T.main)
    i_exp = src.find('config["OUTPUT_ROOT"] = str(Path(config["OUTPUT_ROOT"]) / exp_name)')
    i_var = src.find("_apply_model_variant_overrides(config)")
    ok = (i_exp != -1) and (i_var != -1) and (i_exp < i_var)
    return ok, f"exp-name 位置={i_exp}  variant 位置={i_var}（须前者更小）"


def test_B_effect() -> tuple[bool, str]:
    tmp = tempfile.mkdtemp()
    cfg = {
        "OUTPUT_ROOT": str(Path(tmp) / "myexp"),
        "MODEL_NAME": "predict_p",
        "MODEL_VARIANT": "v3",
    }
    T._apply_model_variant_overrides(cfg)
    out_dir = str(cfg.get("OUTPUT_DIR", ""))
    ok = "myexp" in out_dir.replace("\\", "/") and out_dir.endswith("predict_p_v3")
    return ok, f"OUTPUT_DIR={out_dir}"


def main() -> int:
    results = []
    for name, fn in (("A 顺序", test_A_order), ("B 效果", test_B_effect)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
