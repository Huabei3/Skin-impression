"""F03 判别实验：样本级划分必须"喊出来"，STRICT_SPLIT 时必须直接中止。

跑法（仓库根目录）：
    python predict_p/tests/check_F03.py

判据：
    A 默认：stable_by_id_hash + STRICT_SPLIT=False → 只告警，不抛异常（不破坏现有命令）。
    B 严格：STRICT_SPLIT=True → 抛 ValueError，且消息里含 "身份泄漏"。
    C 安全策略：manual_prefix 不受影响（不会误伤 --race 的正确用法）。
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

from predict_p.config import Config  # noqa: E402
from predict_p.data.dataset import FacialPreferenceDataset  # noqa: E402


class _Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records: list[str] = []

    def emit(self, record):  # noqa: D102
        self.records.append(record.getMessage())


def _bare(strategy: str, strict: bool, data_items=None) -> FacialPreferenceDataset:
    obj = FacialPreferenceDataset.__new__(FacialPreferenceDataset)
    obj.split_strategy = strategy
    obj.strict_split = strict
    obj.split = "train"
    obj.data_items = data_items if data_items is not None else []
    obj.val_ratio = 0.15
    obj.test_ratio = 0.15
    obj.seed = 666
    obj.valid_prefixes = None
    obj.test_prefixes = None
    obj.split_export_path = None
    return obj


def test_A_warn_only() -> tuple[bool, str]:
    cap = _Capture()
    logging.getLogger("predict_p.data.dataset").addHandler(cap)
    try:
        _bare("stable_by_id_hash", strict=False)._split_dataset_by_items()
        ok = any("身份泄漏" in m for m in cap.records)
    finally:
        logging.getLogger("predict_p.data.dataset").removeHandler(cap)
    return ok, f"告警出现={ok}  记录={cap.records[:1]}"


def test_B_strict_raises() -> tuple[bool, str]:
    try:
        _bare("stable_by_id_hash", strict=True)._split_dataset_by_items()
        return False, "未抛异常（期望 ValueError）"
    except ValueError as e:
        return ("身份泄漏" in str(e)), f"ValueError: {str(e)[:60]}..."


def test_C_manual_prefix_unaffected() -> tuple[bool, str]:
    try:
        _bare("manual_prefix", strict=True)._split_dataset_by_items()
        return True, "manual_prefix 在 STRICT_SPLIT=True 下正常返回"
    except ValueError as e:
        return False, f"误伤 manual_prefix：{e}"


def test_D_config_default() -> tuple[bool, str]:
    v = Config.get_config_dict().get("STRICT_SPLIT")
    return v is False, f"Config.STRICT_SPLIT={v}（期望 False，保持向后兼容）"


def main() -> int:
    results = []
    for name, fn in (("A 默认仅告警", test_A_warn_only),
                     ("B 严格中止", test_B_strict_raises),
                     ("C 不误伤 manual", test_C_manual_prefix_unaffected),
                     ("D 默认值", test_D_config_default)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
