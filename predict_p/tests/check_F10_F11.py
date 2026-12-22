"""F10 + F11 判别实验。

跑法（仓库根目录）：
    python predict_p/tests/check_F10_F11.py

F10（ckpt 指纹）
    A 落盘：`_save_best` 产出的 ckpt 必须含 `fingerprint`，且有 git_hash 字段。
    B 稳定：同 config 两次调用指纹一致；不同 ATTRIBUTE_HEAD_NAMES 必须不同。
    C split 指纹：config 带 SPLIT_EXPORT_PATH 且文件存在时，必须出现 split_sha256。

F11（标度显式化）
    D auto 与旧行为一致：max>1.5 → ÷10；max≤1.5 → 不变。
    E label_scale=10：0–10 的 target 一律 ÷10（与 batch 内 max 无关）。
    F label_scale=1：即使 max>1.5 也不除。
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable  # noqa: E402

ensure_trainer_importable()

from predict_p.loss import ScoreOnlyLoss  # noqa: E402
from predict_p.trainer import Trainer  # noqa: E402


def _bare_trainer(cfg_extra: dict | None = None) -> Trainer:
    t = Trainer.__new__(Trainer)
    t.device = torch.device("cpu")
    t.model = torch.nn.Linear(3, 1)
    t.optimizer = torch.optim.SGD(t.model.parameters(), lr=0.1)
    t.scheduler = None
    t.config = {"CHECKPOINT_DIR": "", "RESULT_DIR": ""}
    if cfg_extra:
        t.config.update(cfg_extra)
    return t


def test_A_ckpt_has_fingerprint() -> tuple[bool, str]:
    t = _bare_trainer()
    tmp = Path(tempfile.mkdtemp())
    t.config["CHECKPOINT_DIR"] = str(tmp / "ckpt")
    t.config["RESULT_DIR"] = str(tmp / "res")
    (tmp / "ckpt").mkdir()
    (tmp / "res").mkdir()
    t.config["ATTRIBUTE_HEAD_NAMES"] = ["01Preference", "02Attractiveness"]
    t._save_best(0, {"val_loss": 1.0, "pearson_r": 0.9})
    ck = torch.load(tmp / "ckpt" / "best_model.pth", map_location="cpu")
    fp = ck.get("fingerprint", {})
    ok = bool(fp) and ("git_hash" in fp)
    return ok, f"fingerprint.git_hash={fp.get('git_hash')!r}  attrs={fp.get('attribute_names')}"


def test_B_fingerprint_stable() -> tuple[bool, str]:
    cfg_a = {"ATTRIBUTE_HEAD_NAMES": ["01Preference"], "NAN_HANDLING": "loss_mask"}
    cfg_b = {"ATTRIBUTE_HEAD_NAMES": ["01Preference", "02Attractiveness"], "NAN_HANDLING": "loss_mask"}
    a1 = Trainer._fingerprint(dict(cfg_a))
    a2 = Trainer._fingerprint(dict(cfg_a))
    b1 = Trainer._fingerprint(dict(cfg_b))
    ok = (a1 == a2) and (a1 != b1)
    return ok, f"同配置一致={a1 == a2}  不同属性不同={a1 != b1}"


def test_C_split_sha() -> tuple[bool, str]:
    tmp = Path(tempfile.mkdtemp()) / "split_result.xlsx"
    tmp.write_bytes(b"dummy-split-content")
    fp = Trainer._fingerprint({"SPLIT_EXPORT_PATH": str(tmp)})
    ok = "split_sha256" in fp and len(str(fp["split_sha256"])) == 16
    return ok, f"split_sha256={fp.get('split_sha256')}"


def _loss(scale) -> ScoreOnlyLoss:
    return ScoreOnlyLoss({"LOSS": {"label_smoothing": 0.0, "pearson_weight": 0.0,
                                   "pearson_min_samples": 8, "label_scale": scale}})


def test_D_auto_legacy() -> tuple[bool, str]:
    crit = _loss("auto")
    lo = crit._maybe_normalize_target_score(torch.tensor([[0.2, 0.8]]))
    hi = crit._maybe_normalize_target_score(torch.tensor([[2.0, 8.0]]))
    ok = torch.allclose(lo, torch.tensor([[0.2, 0.8]])) and torch.allclose(hi, torch.tensor([[0.2, 0.8]]))
    return ok, f"≤1.5 不变={lo.tolist()}  >1.5 时÷10={hi.tolist()}"


def test_E_scale10() -> tuple[bool, str]:
    crit = _loss(10)
    out = crit._maybe_normalize_target_score(torch.tensor([[1.0, 1.2]]))   # max<1.5 也照样除
    ok = torch.allclose(out, torch.tensor([[0.1, 0.12]]))
    return ok, f"label_scale=10 → {out.tolist()}（期望 [[0.1,0.12]]）"


def test_F_scale1() -> tuple[bool, str]:
    crit = _loss(1)
    out = crit._maybe_normalize_target_score(torch.tensor([[2.0, 8.0]]))
    ok = torch.allclose(out, torch.tensor([[2.0, 8.0]]))
    return ok, f"label_scale=1 → {out.tolist()}（期望不除）"


def main() -> int:
    results = []
    for name, fn in (("F10-A 指纹落盘", test_A_ckpt_has_fingerprint),
                     ("F10-B 指纹稳定", test_B_fingerprint_stable),
                     ("F10-C split 指纹", test_C_split_sha),
                     ("F11-D auto 旧行为", test_D_auto_legacy),
                     ("F11-E scale=10", test_E_scale10),
                     ("F11-F scale=1", test_F_scale1)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
