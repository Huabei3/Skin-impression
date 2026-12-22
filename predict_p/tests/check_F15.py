"""F15 判别实验：AUGMENTATION.horizontal_flip 必须真的控制水平翻转。

跑法（仓库根目录）：
    python predict_p/tests/check_F15.py

判据：
    A 配置生效：horizontal_flip=False 时 train transform 里不应有 RandomHorizontalFlip；
               =True 时必须有且 p=0.5。
    B 推断正确：`_infer_hflip_p` 对上述两种 transform 分别返回 0.0 / 0.5。
    C 旧行为对照：无论配置如何都翻转（旧实现）会让 A 的 False 分支失败 ——
              这里用"若仍返回 0.5 则判 FAIL"来表达。
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

import torchvision.transforms as T  # noqa: E402

from predict_p.data.dataset import _infer_hflip_p, get_data_transforms  # noqa: E402

BASE_CFG = {"FACE_INPUT_SIZE": (224, 224), "AUGMENTATION": {"rotation_degree": 10,
                                                            "enable_color_jitter": False}}


def _has_flip(tf) -> bool:
    return any(isinstance(t, T.RandomHorizontalFlip) for t in tf.transforms)


def test_A_config() -> tuple[bool, str]:
    on = get_data_transforms({**BASE_CFG, "AUGMENTATION": {**BASE_CFG["AUGMENTATION"], "horizontal_flip": True}}, "train")
    off = get_data_transforms({**BASE_CFG, "AUGMENTATION": {**BASE_CFG["AUGMENTATION"], "horizontal_flip": False}}, "train")
    ok = _has_flip(on) and not _has_flip(off)
    return ok, f"flip=True 含翻转={_has_flip(on)}  flip=False 含翻转={_has_flip(off)}"


def test_B_infer() -> tuple[bool, str]:
    on = get_data_transforms({**BASE_CFG, "AUGMENTATION": {**BASE_CFG["AUGMENTATION"], "horizontal_flip": True}}, "train")
    off = get_data_transforms({**BASE_CFG, "AUGMENTATION": {**BASE_CFG["AUGMENTATION"], "horizontal_flip": False}}, "train")
    p_on, p_off = _infer_hflip_p(on), _infer_hflip_p(off)
    ok = abs(p_on - 0.5) < 1e-9 and p_off == 0.0
    return ok, f"推断 p：on={p_on}  off={p_off}（期望 0.5 / 0.0）"


def main() -> int:
    results = []
    for name, fn in (("A 配置生效", test_A_config), ("B 推断正确", test_B_infer)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
