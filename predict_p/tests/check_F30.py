"""F30 判别实验：未训练的 head 必须被识别并标记，不报错、不静默。

判据：
  1. head_coverage 统计正确
  2. untrained_heads 只包含有效样本数为 0 的 head
  3. 全 0 时不抛异常
  4. 真实 GT 上：SA 的 train split 里 02/04/09/10 必须进 untrained_heads
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from predict_p.data.dataset import FacialPreferenceDataset  # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


print("=" * 60)
print("F30")
print("=" * 60)

ATTRS = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative", "05Youth",
         "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]
D = Path("/root/autodl-tmp")
if not (D / "gt" / "toMax_gt.xlsx").exists():
    D = Path(r"D:\work\VIVOSkinExpe\toMax")

# ---- 1~3. 合成数据：直接调用 _compute_head_coverage ----
print("[1-3] 合成 dataset：head B 全 0")
ds = object.__new__(FacialPreferenceDataset)
ds._attr_names = ["A", "B", "C"]
ds.data_items = []
for i in range(10):
    mask = [1.0, 0.0, 1.0] if i < 6 else [0.0, 0.0, 1.0]
    ds.data_items.append({"attribute_mask": tuple(mask)})
try:
    ds._compute_head_coverage()
    check("no exception", True)
    check("head_coverage correct", ds.head_coverage == {"A": 6, "B": 0, "C": 10}, str(ds.head_coverage))
    check("untrained_heads == ['B']", ds.untrained_heads == ["B"], str(ds.untrained_heads))
except Exception as e:  # noqa: BLE001
    check("no exception", False, f"{type(e).__name__}: {e}")

print("[3b] 全部 head 都有数据 -> untrained_heads 为空")
ds2 = object.__new__(FacialPreferenceDataset)
ds2._attr_names = ["A", "B"]
ds2.data_items = [{"attribute_mask": (1.0, 1.0)} for _ in range(3)]
ds2._compute_head_coverage()
check("untrained_heads empty", ds2.untrained_heads == [], str(ds2.untrained_heads))

# ---- 4. 真实 GT：SA 的 train split ----
print("[4] 真实 GT：SA train split 的 untrained_heads")
try:
    d = FacialPreferenceDataset(
        face_rgb_root=D / "rendered_face", face_uv_root=D / "rendered_face_uv",
        gt_excel_path=D / "gt" / "toMax_gt.xlsx", split="train",
        global_rgb_root=D / "rendered_2max",
        allowed_ids=["07", "08"], split_strategy="legacy",
        attribute_names=ATTRS, attribute_gt_dir=str(D / "gt"),
        nan_handling="loss_mask",
    )
    cov = d.head_coverage
    print("    coverage:", {k: v for k, v in cov.items() if v == 0} or "none zero")
    expect_dead = {"02Attractiveness", "04Cooperative", "09Fair", "10Ruddy"}
    got_dead = set(d.untrained_heads)
    check("SA dead heads contain expected set", expect_dead.issubset(got_dead),
          f"expect⊇{sorted(expect_dead)} got={sorted(got_dead)}")
    check("01Preference has data", cov.get("01Preference", 0) > 0, f"n={cov.get('01Preference')}")
    check("untrained_heads is a list", isinstance(d.untrained_heads, list))
except Exception as e:  # noqa: BLE001
    check("real-GT coverage", False, f"{type(e).__name__}: {e}")

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
sys.exit(0 if not FAIL else 1)
