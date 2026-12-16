"""测试用的最小环境垫片：在缺少可选依赖的机器上让 predict_p 可以被 import。

不改变任何被测逻辑，只在 sys.modules 里注入空壳模块。
"""
from __future__ import annotations

import importlib
import sys
import types


def stub_missing(name: str, attrs: list[str]) -> None:
    try:
        importlib.import_module(name)
        return
    except Exception:  # noqa: BLE001
        pass
    mod = types.ModuleType(name)
    for a in attrs:
        setattr(mod, a, type(a, (), {"__init__": lambda self, *a, **k: None}))
    sys.modules[name] = mod


def ensure_trainer_importable() -> None:
    """trainer.py 顶部 `from torch.utils.tensorboard import SummaryWriter`。"""
    if "torch.utils.tensorboard" not in sys.modules:
        try:
            importlib.import_module("torch.utils.tensorboard")
        except Exception:  # noqa: BLE001
            class _DummyWriter:
                def __init__(self, *a, **k):
                    pass

                def add_scalar(self, *a, **k):
                    pass

                def close(self):
                    pass

            tb = types.ModuleType("torch.utils.tensorboard")
            tb.SummaryWriter = _DummyWriter
            sys.modules["torch.utils.tensorboard"] = tb


def ensure_dataset_importable() -> None:
    ensure_trainer_importable()
    stub_missing("openpyxl", ["load_workbook", "Workbook"])
    stub_missing("sklearn", ["model_selection"])
