"""F07 判别实验：图像输入必须保持长宽比（不再强制拉伸）。

跑法（仓库根目录）：
    python predict_p/tests/check_F07.py

判据：
    A pad 模式几何：400×300（4:3）→ 输出 224×224，非黑内容区必须为 224×168 且居中。
    B pad 模式几何：640×360（16:9）→ 非黑内容区 224×126。
    C stretch 模式（旧行为对照）：上面两张图的内容区都必须是 224×224
      ⇒ 证明该实验能区分"拉伸"与"等比+填充"。
    D transform 接线：IMAGE_RESIZE_MODE=pad 时 get_data_transforms 的首个算子为
      ResizeKeepAspect；=stretch 时为 torchvision.Resize。
    E 下游不炸：transform 全链路（含 ToTensor/Normalize）输出张量形状为 (3,224,224)。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

import torchvision.transforms as T  # noqa: E402

from predict_p.data.dataset import ResizeKeepAspect, _resize_keep_aspect, get_data_transforms  # noqa: E402


def _img(w: int, h: int) -> Image.Image:
    arr = np.full((h, w, 3), 255, dtype=np.uint8)
    return Image.fromarray(arr)


def _content_box(img: Image.Image) -> tuple[int, int]:
    arr = np.asarray(img.convert("RGB"))
    mask = arr.sum(axis=2) > 8                      # 非黑像素
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    return int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1)


def test_A_pad_43() -> tuple[bool, str]:
    out = _resize_keep_aspect(_img(400, 300), (224, 224))
    cw, ch = _content_box(out)
    ok = out.size == (224, 224) and (cw, ch) == (224, 168)
    return ok, f"输出={out.size} 内容区={cw}x{ch}（期望 224x168）"


def test_B_pad_169() -> tuple[bool, str]:
    out = _resize_keep_aspect(_img(640, 360), (224, 224))
    cw, ch = _content_box(out)
    ok = (cw, ch) == (224, 126)
    return ok, f"内容区={cw}x{ch}（期望 224x126）"


def test_C_stretch_control() -> tuple[bool, str]:
    boxes = []
    for w, h in ((400, 300), (640, 360)):
        out = T.Resize((224, 224))(_img(w, h))
        boxes.append(_content_box(out))
    ok = all(b == (224, 224) for b in boxes)
    return ok, f"stretch 模式内容区={boxes}（期望全为 224x224，即长宽比已丢失）"


def test_D_transform_wired() -> tuple[bool, str]:
    base = {"FACE_INPUT_SIZE": (224, 224), "AUGMENTATION": {}}
    pad_first = get_data_transforms({**base, "IMAGE_RESIZE_MODE": "pad"}, "val").transforms[0]
    str_first = get_data_transforms({**base, "IMAGE_RESIZE_MODE": "stretch"}, "val").transforms[0]
    ok = isinstance(pad_first, ResizeKeepAspect) and isinstance(str_first, T.Resize)
    return ok, f"pad→{type(pad_first).__name__}  stretch→{type(str_first).__name__}"


def test_E_pipeline_ok() -> tuple[bool, str]:
    tf = get_data_transforms({"FACE_INPUT_SIZE": (224, 224), "AUGMENTATION": {},
                              "IMAGE_RESIZE_MODE": "pad"}, "val")
    t = tf(_img(400, 300))
    ok = tuple(t.shape) == (3, 224, 224)
    return ok, f"张量形状={tuple(t.shape)}"


def main() -> int:
    results = []
    for name, fn in (("A pad 4:3", test_A_pad_43),
                     ("B pad 16:9", test_B_pad_169),
                     ("C stretch 对照", test_C_stretch_control),
                     ("D transform 接线", test_D_transform_wired),
                     ("E 全链路形状", test_E_pipeline_ok)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
