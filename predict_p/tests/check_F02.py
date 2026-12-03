"""F02 判别实验：模型择优是否真的按 val_Pearson_r，且 validate 带上了 mask。

跑法（仓库根目录）：
    python predict_p/tests/check_F02.py

判据（五条全过才算 PASS）：
    A 择优逻辑：更低的 val_loss 但更低的 val_r → 必须**不**判为改进；
               更高的 val_r → 判为改进；无 r / r=nan → 不判为改进。
    B 旧判据对照：同一组数用旧规则（`val_loss < best`）必须接受那个"更差"的 epoch，
               证明实验有区分力。
    C validate 传 mask：源码里 `criterion(...)` 的第三个实参必须来自
               `batch.get("attribute_mask")`。
    D 落盘标记：`_save_best` 写出的 `best_metrics.json` 必须含 `selected_by=val_pearson_r`。
    E resume 恢复：从 ckpt 恢复后 `best_val_r` 必须等于 ckpt 里的 r（不会把第一个 epoch 当 best）。

退出码：0 = PASS，1 = FAIL
"""
from __future__ import annotations

import importlib
import inspect
import json
import math
import sys
import tempfile
import types
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))


def _stub_missing(name: str, attrs: list[str]) -> None:
    """本实验只需要 trainer 的纯逻辑，不训练、不写 tensorboard。

    在缺少可选依赖（tensorboard / sklearn / openpyxl）的机器上注入空壳模块，
    使得 `import predict_p.trainer` 能通过，而不会真的用到它们。
    """
    try:
        importlib.import_module(name)
        return
    except Exception:  # noqa: BLE001
        pass
    mod = types.ModuleType(name)
    for a in attrs:
        setattr(mod, a, type(a, (), {"__init__": lambda self, *a, **k: None,
                                      "__call__": lambda self, *a, **k: None}))
    sys.modules[name] = mod


class _DummyWriter:
    def __init__(self, *a, **k):
        pass

    def add_scalar(self, *a, **k):
        pass

    def close(self):
        pass


if "torch.utils.tensorboard" not in sys.modules:
    _tb = types.ModuleType("torch.utils.tensorboard")
    _tb.SummaryWriter = _DummyWriter
    sys.modules["torch.utils.tensorboard"] = _tb

_stub_missing("openpyxl", ["load_workbook", "Workbook"])
_stub_missing("sklearn", ["model_selection"])

from predict_p.trainer import Trainer  # noqa: E402


def _bare_trainer() -> Trainer:
    t = Trainer.__new__(Trainer)          # 跳过 __init__（不建 dataloader/不连 GPU）
    t.device = torch.device("cpu")
    t.model = torch.nn.Linear(3, 1)
    t.optimizer = torch.optim.SGD(t.model.parameters(), lr=0.1)
    t.scheduler = None
    t.best_val_loss = float("inf")
    t.best_val_r = -float("inf")
    t.patience_counter = 0
    t.start_epoch = 0
    t._reset_feminine_head = False        # resume 路径会读这个开关
    return t


def test_A_criterion() -> tuple[bool, str]:
    t = _bare_trainer()
    seq = [
        ("r=0.80", {"val_loss": 0.50, "pearson_r": 0.80}, True),
        ("loss 更低但 r 更低", {"val_loss": 0.40, "pearson_r": 0.79}, False),
        ("loss 更低且 r 更高", {"val_loss": 0.45, "pearson_r": 0.85}, True),
        ("没有 r 字段", {"val_loss": 0.30}, False),
        ("r=nan", {"val_loss": 0.30, "pearson_r": float("nan")}, False),
    ]
    rows, ok = [], True
    for name, vm, expect in seq:
        got = t._is_improved(vm)
        ok = ok and (got == expect)
        if got:                                   # 模拟真实流程：改进才更新 best
            t.best_val_r = float(vm["pearson_r"])
            t.best_val_loss = float(vm["val_loss"])
        rows.append(f"{name}→{got}(期望{expect})")
    return ok, "  ".join(rows)


def test_B_legacy_rule() -> tuple[bool, str]:
    """复刻旧判据：`improved = val_loss < best_val_loss`。"""
    best_loss = 0.50
    cand = {"val_loss": 0.40, "pearson_r": 0.79}
    legacy_accept = cand["val_loss"] < best_loss
    t = _bare_trainer()
    t.best_val_r = 0.80
    new_accept = t._is_improved(cand)
    ok = legacy_accept and not new_accept
    return ok, (f"候选(loss=0.40, r=0.79) 在 best(loss=0.50, r=0.80) 之后："
                f"旧规则={legacy_accept}，新规则={new_accept}（期望 True / False）")


def test_C_mask_passed() -> tuple[bool, str]:
    src = inspect.getsource(Trainer.validate)
    has_read = "val_attr_mask = batch.get(\"attribute_mask\"" in src
    has_pass = "self.criterion(pred_logits, target_score, val_attr_mask)" in src
    ok = has_read and has_pass
    return ok, f"读取 mask={has_read}  传入 mask={has_pass}"


def test_D_selected_by() -> tuple[bool, str]:
    t = _bare_trainer()
    tmp = Path(tempfile.mkdtemp())
    t.config = {"CHECKPOINT_DIR": str(tmp / "ckpt"), "RESULT_DIR": str(tmp / "res")}
    (tmp / "ckpt").mkdir(parents=True)
    (tmp / "res").mkdir(parents=True)
    t._save_best(0, {"val_loss": 1.0, "pearson_r": 0.9, "selected_by": "val_pearson_r"})
    payload = json.loads((tmp / "res" / "best_metrics.json").read_text(encoding="utf-8"))
    ok = payload.get("selected_by") == "val_pearson_r" and (tmp / "ckpt" / "best_model.pth").is_file()
    return ok, f"best_metrics.json={payload}  文件已写={ok}"


def test_E_resume() -> tuple[bool, str]:
    t = _bare_trainer()
    tmp = Path(tempfile.mkdtemp()) / "ck.pth"
    torch.save({
        "epoch": 5,
        "model_state_dict": t.model.state_dict(),
        "optimizer_state_dict": t.optimizer.state_dict(),
        "scheduler_state_dict": None,
        "config": {},
        "metrics": {"val_loss": 1.234, "pearson_r": 0.9105},
    }, tmp)
    t._resume_from_checkpoint(str(tmp))
    ok = (t.start_epoch == 6
          and abs(t.best_val_r - 0.9105) < 1e-9
          and abs(t.best_val_loss - 1.234) < 1e-9
          and math.isfinite(t.best_val_r))
    return ok, f"start_epoch={t.start_epoch}  best_val_r={t.best_val_r}  best_val_loss={t.best_val_loss}"


def main() -> int:
    checks = [
        ("A 择优逻辑  ", test_A_criterion),
        ("B 旧判据对照", test_B_legacy_rule),
        ("C 传 mask   ", test_C_mask_passed),
        ("D 落盘标记  ", test_D_selected_by),
        ("E resume    ", test_E_resume),
    ]
    results = []
    for name, fn in checks:
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")

    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
