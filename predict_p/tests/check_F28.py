"""F28 判别实验：只保留 loss_mask，删除 skip_sample / fallback_0.5。

判据：
  1. 传 --nan-handling skip_sample / fallback_0.5 必须被 argparse 拒绝
  2. dataset 构造时传非法 nan_handling 必须抛 ValueError
  3. 部分缺失的样本必须被保留（mask 含 0，样本不丢）
  4. 全量 GT 上样本数 = 23100（一个都不丢）
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

OK = []
FAIL = []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(f"{name} {detail}")
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


print("=" * 60)
print("F28")
print("=" * 60)

# ---- 1. argparse 拒绝旧选项 ----
print("[1] argparse 拒绝 fallback_0.5 / skip_sample")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import argparse  # noqa: E402


def _make_parser_choices():
    """从 train.py 源码里直接读 --nan-handling 的 choices，避免 import trainer
    （trainer 需要 tensorboard，本地未必装了）。"""
    src = (Path(__file__).resolve().parents[1] / "train.py").read_text(encoding="utf-8")
    i = src.index('"--nan-handling"')
    seg = src[i:i + 600]
    j = seg.index("choices=")
    k = seg.index("]", j)
    import ast as _ast
    return _ast.literal_eval(seg[j + len("choices="):k + 1])


choices = _make_parser_choices()
print(f"    choices = {choices}")
for bad in ["fallback_0.5", "skip_sample"]:
    check(f"--nan-handling {bad} not in choices", bad not in choices)
check("--nan-handling loss_mask in choices", "loss_mask" in choices)

# 用真实 argparse 再确认一次会被拒
p = argparse.ArgumentParser()
p.add_argument("--nan-handling", default="loss_mask", choices=choices)
for bad in ["fallback_0.5", "skip_sample"]:
    try:
        p.parse_args(["--nan-handling", bad])
        check(f"argparse rejects {bad}", False, "accepted")
    except SystemExit:
        check(f"argparse rejects {bad}", True)

# ---- 2. dataset 直接构造非法值 ----
print("[2] dataset 构造拒绝非法 nan_handling")
from predict_p.data.dataset import FacialPreferenceDataset  # noqa: E402

D = Path("/root/autodl-tmp")
if not (D / "gt" / "toMax_gt.xlsx").exists():
    D = Path(r"D:\work\VIVOSkinExpe\toMax")

for bad in ["skip_sample", "fallback_0.5"]:
    try:
        FacialPreferenceDataset(
            face_rgb_root=D / "rendered_face", face_uv_root=D / "rendered_face_uv",
            gt_excel_path=D / "gt" / "toMax_gt.xlsx", split="train",
            global_rgb_root=D / "rendered_2max", nan_handling=bad,
        )
        check(f"dataset(nan_handling={bad}) raises", False, "no exception")
    except ValueError:
        check(f"dataset(nan_handling={bad}) raises ValueError", True)

# ---- 3 & 4. 部分缺失样本保留 + 全量样本数 ----
print("[3] 部分缺失样本必须保留")
print("[4] 全量样本数 = 23100")
try:
    import numpy as np
    import pandas as pd

    gtdir = D / "gt"
    attrs = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative", "05Youth",
             "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]
    n_total = 0
    for a in attrs:
        f = gtdir / f"toMax_gt_{a}.xlsx"
        if not f.exists():
            continue
        x = pd.ExcelFile(f)
        n_total = max(n_total, sum(len(pd.read_excel(x, sheet_name=s)) for s in x.sheet_names))
    check("raw GT rows = 23100", n_total == 23100, f"got {n_total}")

    ds = FacialPreferenceDataset(
        face_rgb_root=D / "rendered_face", face_uv_root=D / "rendered_face_uv",
        gt_excel_path=D / "gt" / "toMax_gt.xlsx", split="train",
        global_rgb_root=D / "rendered_2max",
        allowed_ids=["07", "08"], split_strategy="legacy",
        attribute_names=attrs, attribute_gt_dir=str(gtdir),
        nan_handling="loss_mask",
    )
    n_loaded = len(ds.data_items)
    # legacy 划分会切走 val/test，因此不能直接比 4620；改为比对"全量加载数"
    n_all = len(getattr(ds, "_all_data_items_for_export", ds.data_items))
    check("loader keeps all samples (no drop)", n_all == 4620, f"got {n_all} (expect 4620 = 2 models x 2310)")
    check("train split non-empty", n_loaded > 0, f"train={n_loaded}")

    # 找一个部分缺失的样本：02Attractiveness 在 SA 全缺
    semi = None
    for it in ds.data_items:
        m = it.get("attribute_mask")
        if m is not None and 0.0 in list(np.asarray(m).ravel()) and 1.0 in list(np.asarray(m).ravel()):
            semi = it
            break
    check("found partially-missing sample kept in dataset", semi is not None)
    if semi is not None:
        m = np.asarray(semi["attribute_mask"]).ravel()
        check("its mask has both 0 and 1", (m.min() == 0.0) and (m.max() == 1.0),
              f"mask={m.tolist()}")
except Exception as e:  # noqa: BLE001
    check("dataset-level checks", False, f"{type(e).__name__}: {e}")

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
if FAIL:
    for f in FAIL:
        print("  -", f)
sys.exit(0 if not FAIL else 1)
