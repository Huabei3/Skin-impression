"""生成 data_check.xlsx 覆盖矩阵（audit F32 / F38）。

**与推理同构**：不再自己解析 Excel 列，而是走真实的 `create_data_loaders`
→ `FacialPreferenceDataset` → `_split_dataset_by_items` 路径，直接读
`head_coverage` / `untrained_heads`。因此：

  - split 规则改（legacy / loso）时，本表自动跟着变；
  - 分母永远是该 split 的真实样本数，不会混用两套划分；
  - 输出与训练/推理看到的 `attribute_mask` 逐条一致。

行 = split（train/valid/test），列 = 10 个属性，值 = 该 split 内 mask==1 的样本数。
为 0 的格子区分两种：
  - 灰 "不适用"：该 race 从设计上就没采集（02/04/09/10，以及 03 对男性模特）
  - 红 "缺失"  ：该 race 本应有，但当前 split 内没有（应当报警）

每个 race 一个 sheet；另加 `_meta` sheet 记录划分模式与数据源。

用法：
  python predict_p/scripts/gen_data_check_matrix.py \
      --data-root /root/autodl-tmp \
      --out /root/autodl-tmp/deepskin/predict_p/output/data_check_matrix.xlsx \
      --split-mode legacy
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


ATTRS = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative", "05Youth",
         "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]

# 设计上「该 race 就不采」的属性（论文 3.2.4 + 2026-12-10 实测确认）
NOT_COLLECTED = {
    "CA": {"02Attractiveness", "04Cooperative"},
    "AS": set(),
    "SA": {"02Attractiveness", "04Cooperative", "09Fair", "10Ruddy"},
    "AF": {"02Attractiveness", "04Cooperative", "09Fair", "10Ruddy"},
}

RED = PatternFill("solid", fgColor="FFC7CE")
GREY = PatternFill("solid", fgColor="E7E6E6")
HEAD_FILL = PatternFill("solid", fgColor="DDEBF7")


def build_via_loaders(data_root: Path, split_mode: str, race: str, fold_model,
                      holdout_scene: str, mask_root: str) -> dict:
    """用与推理完全相同的路径构造 train/val/test 三个 loader，读取 head_coverage。"""
    from predict_p.config import Config
    from predict_p.data.dataset import create_data_loaders
    from predict_p.train import (_apply_model_variant_overrides, _apply_race_overrides,
                                 _apply_loso_overrides)

    cfg = Config.get_config_dict()
    cfg.update({
        "FACE_RGB_ROOT": str(data_root / "rendered_face"),
        "FACE_UV_ROOT": str(data_root / "rendered_face_uv"),
        "GLOBAL_RGB_ROOT": str(data_root / "rendered_2max"),
        "GT_EXCEL_PATH": str(data_root / "gt" / "toMax_gt.xlsx"),
        "ATTRIBUTE_GT_DIR": str(data_root / "gt"),
        "MODEL_VARIANT": "v3",
        "MULTI_HEAD": True,
        "ATTRIBUTE_HEAD_NAMES": list(ATTRS),
        "NAN_HANDLING": "loss_mask",
        "MASK_ROOT": mask_root,
    })
    cfg.setdefault("DATALOADER", {})["num_workers"] = 0
    _apply_model_variant_overrides(cfg)
    _apply_race_overrides(cfg, race)
    if split_mode == "loso":
        if not fold_model:
            raise SystemExit("--split-mode loso 需要 --fold-model")
        _apply_loso_overrides(cfg, race, fold_model, holdout_scene)

    tr, va, te = create_data_loaders(cfg)
    out = {}
    for name, dl in (("train", tr), ("valid", va), ("test", te)):
        ds = dl.dataset
        cov = dict(getattr(ds, "head_coverage", {}) or {})
        out[name] = {
            "coverage": {a: int(cov.get(a, 0)) for a in ATTRS},
            "untrained": list(getattr(ds, "untrained_heads", []) or []),
            "n": len(ds.data_items),
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--split-mode", choices=["legacy", "loso"], default="legacy")
    ap.add_argument("--fold-model", default=None, help="loso 模式下的留出模特，如 m08")
    ap.add_argument("--holdout-scene", default="rs02")
    ap.add_argument("--mask-root", default=None)
    args = ap.parse_args()

    data_root = Path(args.data_root)
    mask_root = args.mask_root or os.environ.get("MASK_ROOT") or "/root/autodl-tmp/mask"

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    meta = wb.create_sheet("_meta")
    meta.append(["key", "value"])
    for k, v in [("data_root", str(data_root)),
                 ("mask_root", str(mask_root)),
                 ("split_mode", args.split_mode),
                 ("fold_model", args.fold_model or "-"),
                 ("holdout_scene", args.holdout_scene if args.split_mode == "loso" else "-"),
                 ("source", "create_data_loaders (same path as inference)")]:
        meta.append([k, v])
    meta.column_dimensions["A"].width = 18
    meta.column_dimensions["B"].width = 60

    for race in ("CA", "AS", "SA", "AF"):
        res = build_via_loaders(data_root, args.split_mode, race,
                                args.fold_model, args.holdout_scene, mask_root)
        ws = wb.create_sheet(race)
        ws.append(["split", "n_samples"] + ATTRS + ["total_valid", "note"])
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = HEAD_FILL
            c.alignment = Alignment(horizontal="center")

        for sp in ("train", "valid", "test"):
            cov = res[sp]["coverage"]
            n_split = res[sp]["n"]
            row = [sp, n_split] + [cov[a] for a in ATTRS]
            total = sum(cov[a] for a in ATTRS)

            notes = []
            for a in ATTRS:
                if cov[a] == 0:
                    if a in NOT_COLLECTED[race] or a == "03Feminine":
                        notes.append(f"{a}=不适用(未采集)")
                    else:
                        notes.append(f"{a}=缺失(应检查)")
            ws.append(row + [total, "; ".join(notes) if notes else "OK"])

            r = ws.max_row
            for i, a in enumerate(ATTRS, start=3):
                cell = ws.cell(row=r, column=i)
                if cov[a] == 0:
                    if a in NOT_COLLECTED[race] or a == "03Feminine":
                        cell.fill = GREY
                    else:
                        cell.fill = RED
                cell.alignment = Alignment(horizontal="center")

        ws.append([])
        ws.append(["untrained_heads(test)", ", ".join(res["test"]["untrained"]) or "none"])
        ws.append(["图例", "灰 = 设计上未采集（不适用） / 红 = 异常缺失"])
        ws.append(["分母", "n_samples = 该 split 真实样本数（与推理一致）"])

        ws.column_dimensions["A"].width = 20
        ws.column_dimensions["B"].width = 11
        for col in "CDEFGHIJKL":
            ws.column_dimensions[col].width = 17
        ws.column_dimensions["M"].width = 12
        ws.column_dimensions["N"].width = 60

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"written: {out}")
    for sn in ("CA", "AS", "SA", "AF"):
        ws = wb[sn]
        for r in range(2, ws.max_row + 1):
            if ws.cell(row=r, column=1).value in ("train", "valid", "test"):
                sp = ws.cell(row=r, column=1).value
                n = ws.cell(row=r, column=2).value
                tot = ws.cell(row=r, column=13).value
                print(f"  {sn} {sp:5s} n={n:6d} total_valid={tot:6d}")


if __name__ == "__main__":
    main()
