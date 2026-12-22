"""诊断：模型是否"真的在看输入亮度"（input L* vs predicted target L*）。

背景
----
GT 里目标 L* 的**组间方差很大**（场景间 [12.9, 46.9]），而模型有可能只学会
`L*_out ≈ g(scene)`——即按场景输出典型值，完全无视输入图当前有多亮。
若如此，推理遇到没见过的 L*（如 70）时，输出仍会落在该场景的典型值上。

本脚本画出三张图（每个 checkout 一份）：
  (a) 输入 L* vs 预测目标 L* 散点，附 y=x 参考线与线性拟合
  (b) 预测目标 L* vs GT 目标 L* 散点（看是否真的学到了目标）
  (c) 按"输入 L* 分箱"的预测 L* 分布（看是否被压成一条水平带）

评估指标（直接量化"是否无视输入"）：
  - slope_a   : 预测 L* 对 输入 L* 的回归斜率。≈0 → 无视输入；≈1 → 纯增量回归
  - r_in      : 预测 L* 与 输入 L* 的相关
  - r_gt      : 预测 L* 与 GT L* 的相关
  - std_ratio : std(pred L*) / std(GT L*)，越小说明输出越"塌"

用法
----
# 有 Lab 输出的模型（A13/A14/A15/A9/A10）
python predict_p/scripts/diag_input_vs_output_L.py \
    --data-root /root/autodl-tmp \
    --exp-name ablation_delta_lab_v3 \
    --race SA \
    --out-dir /root/autodl-tmp/deepskin/predict_p/output/diag \
    --ablation-lab-center --ablation-lab-vec \
    --lab-point-csv /root/autodl-tmp/peggy/lab_point_by_name.csv \
    --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10

# 无 Lab 输出的主模型（full_v3_loss_mask）只出 (a)/(c) 的分数版对照，见 README
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


ATTR_DEFAULT = "01Preference"


def _fit_line(x, y):
    """最小二乘拟合 y = a x + b，返回 (a, b, r)。"""
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    if x.size < 3:
        return np.nan, np.nan, np.nan
    a, b = np.polyfit(x, y, 1)
    r = float(np.corrcoef(x, y)[0, 1])
    return float(a), float(b), r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--exp-name", required=True)
    ap.add_argument("--race", required=True, choices=["CA", "AS", "SA", "AF"])
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--attr", default=ATTR_DEFAULT)
    ap.add_argument("--gt-excel", default=None)
    ap.add_argument("--resume", default=None,
                    help="显式 checkpoint 路径；默认 output/<exp-name>/predict_p_<race>/checkpoints/best_model.pth")
    ap.add_argument("--split", default="test")
    ap.add_argument("--num-workers", type=int, default=4)
    ap.add_argument("--batch-size", type=int, default=16)
    # 模型相关（必须与训练时一致）
    ap.add_argument("--ablation-lab-center", action="store_true")
    ap.add_argument("--ablation-lab-vec", action="store_true")
    ap.add_argument("--lab-point-csv", default=None)
    ap.add_argument("--ablation-delta-lab", action="store_true")
    ap.add_argument("--lab-delta-channels", default="none")
    ap.add_argument("--lab-delta-scale", default="128")
    ap.add_argument("--mask-root", default=None)
    args = ap.parse_args()

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from predict_p.config import Config
    from predict_p.trainer import Trainer
    from predict_p.train import (_apply_model_variant_overrides, _apply_race_overrides)
    from predict_p.test_only import run_test_with_metadata, load_per_attribute_gt

    D = Path(args.data_root)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cfg = Config.get_config_dict()
    cfg.update({
        "FACE_RGB_ROOT": str(D / "rendered_face"),
        "FACE_UV_ROOT": str(D / "rendered_face_uv"),
        "GLOBAL_RGB_ROOT": str(D / "rendered_2max"),
        "GT_EXCEL_PATH": str(Path(args.gt_excel) if args.gt_excel else D / "gt" / "toMax_gt.xlsx"),
        "ATTRIBUTE_GT_DIR": str(D / "gt"),
        "MODEL_VARIANT": "v3",
        "MULTI_HEAD": True,
        "ATTRIBUTE_HEAD_NAMES": ["01Preference", "02Attractiveness", "03Feminine",
                                 "04Cooperative", "05Youth", "06Healthy",
                                 "07Fidelity", "08Harmony", "09Fair", "10Ruddy"],
        "NAN_HANDLING": "loss_mask",
        "ABLATION_LAB_CENTER": bool(args.ablation_lab_center),
        "ABLATION_LAB_VEC": bool(args.ablation_lab_vec),
        "ABLATION_DELTA_LAB": bool(args.ablation_delta_lab),
        "LAB_DELTA_CHANNELS": args.lab_delta_channels,
        "LAB_DELTA_SCALE": args.lab_delta_scale,
    })
    if args.lab_point_csv:
        cfg["LAB_POINT_CSV"] = args.lab_point_csv
    if args.mask_root:
        cfg["MASK_ROOT"] = args.mask_root
    cfg["OUTPUT_ROOT"] = str(D / "deepskin" / "predict_p" / "output" / args.exp_name)
    cfg.setdefault("DATALOADER", {})["num_workers"] = args.num_workers

    _apply_model_variant_overrides(cfg)
    _apply_race_overrides(cfg, args.race)

    ckpt = Path(args.resume) if args.resume else (
        Path(cfg["CHECKPOINT_DIR"]) / "best_model.pth")
    if not ckpt.exists():
        raise SystemExit(f"checkpoint not found: {ckpt}")

    print(f"[diag] exp={args.exp_name} race={args.race} ckpt={ckpt}")
    trainer = Trainer(cfg)
    result = run_test_with_metadata(trainer, ckpt_path=str(ckpt), split=args.split)

    if "centers" not in result:
        raise SystemExit(
            "该 checkpoint 不输出 Lab center（full_v3 等纯打分模型）。\n"
            "本脚本比较的是「输入 L* vs 预测目标 L*」，必须有 center 头。\n"
            "可用 A9/A10/A13/A14/A15 系列 checkpoint。"
        )

    attrs = list(trainer.model.attribute_names)
    ai = attrs.index(args.attr) if args.attr in attrs else 0
    centers = np.asarray(result["centers"], dtype=np.float64)   # (N, 3*C) 原始输出
    meta = result["metadata"]

    # ---- 还原成绝对 target Lab（与 export_to_xlsx 的口径一致）----
    # delta 模式下网络输出的是 Δ，需要按通道加回 lab_point：
    #   channels='lab' -> L/a/b 都是 delta；'l' -> 只有 L* 是 delta；'none' -> 直接是绝对 Lab
    lp_all = np.asarray(result["lab_point"], dtype=np.float64) if "lab_point" in result else None
    ch = str(result.get("lab_delta_channels", "none")).lower()
    chan_mask = {"l": (1, 0, 0), "ab": (0, 1, 1), "lab": (1, 1, 1)}.get(ch, (0, 0, 0))
    if lp_all is not None:
        cm = np.asarray(chan_mask, dtype=np.float64).reshape(1, 3)
        nhead = centers.shape[1] // 3
        lp_rep = np.tile(lp_all, (1, nhead))          # (N, 3*C)
        cm_rep = np.tile(cm, (1, nhead))
        centers = centers + lp_rep * cm_rep
    print(f"[diag] delta channels='{ch}', restored absolute Lab: "
          f"{'yes' if any(chan_mask) else 'no (already absolute)'}")

    # ---- (1) 输入 L*：来自 lab_point（白平衡/CAT 后提取的肤色平均 Lab）----
    # run_test_with_metadata 在 delta 模式下已经内部加回 lab_point，所以 centers 即 pred target Lab。
    # 输入 L* 需要单独取：重新从 dataset 读 lab_point。
    ds = trainer.test_loader.dataset if args.split == "test" else trainer.val_loader.dataset
    lp = np.array([it.get("lab_point", (np.nan,) * 3) for it in ds.data_items], dtype=np.float64)
    L_in = lp[:, 0]
    N = min(len(L_in), centers.shape[0])
    L_in = L_in[:N]
    L_pred = centers[:N, 3 * ai]
    meta = meta[:N]

    # ---- (2) GT 目标 L*：从 toMax_gt_{attr}.xlsx ----
    per_attr_gt, per_attr_lab = load_per_attribute_gt(str(D / "gt"))
    L_gt = np.full(N, np.nan)
    for i, m in enumerate(meta):
        v = per_attr_lab.get(m["original_name"], {}).get(args.attr)
        if v is not None:
            L_gt[i] = float(v[0])

    a, b, r_in = _fit_line(L_in, L_pred)
    _, _, r_gt = _fit_line(L_gt, L_pred)
    std_ratio = float(np.nanstd(L_pred) / max(np.nanstd(L_gt), 1e-9))
    mae_in = float(np.nanmean(np.abs(L_pred - L_in)))
    mae_gt = float(np.nanmean(np.abs(L_pred - L_gt)))

    summary = [
        f"exp={args.exp_name} race={args.race} attr={args.attr} split={args.split} N={N}",
        f"  input  L* range = [{np.nanmin(L_in):.2f}, {np.nanmax(L_in):.2f}]  std={np.nanstd(L_in):.3f}",
        f"  pred   L* range = [{np.nanmin(L_pred):.2f}, {np.nanmax(L_pred):.2f}]  std={np.nanstd(L_pred):.3f}",
        f"  GT     L* range = [{np.nanmin(L_gt):.2f}, {np.nanmax(L_gt):.2f}]  std={np.nanstd(L_gt):.3f}",
        f"  [key] slope(pred~input) = {a:.4f}   r(pred,input) = {r_in:.4f}",
        f"        r(pred, GT)      = {r_gt:.4f}",
        f"        std(pred)/std(GT) = {std_ratio:.4f}",
        f"        MAE(pred, input) = {mae_in:.3f}   MAE(pred, GT) = {mae_gt:.3f}",
        "  判读：slope≈0 -> 完全无视输入亮度（只会输出场景典型值）",
        "        slope≈1 -> 纯增量回归（输出跟着输入平移）",
    ]
    txt = "\n".join(summary)
    print(txt)
    (out_dir / f"diag_{args.exp_name}_{args.race}_{args.attr}.txt").write_text(txt, encoding="utf-8")

    # ================= 画图 =================
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))

    # (a) input vs pred
    ax = axes[0]
    ax.scatter(L_in, L_pred, s=10, alpha=0.45, label="samples")
    lo = min(np.nanmin(L_in), np.nanmin(L_pred), np.nanmin(L_gt))
    hi = max(np.nanmax(L_in), np.nanmax(L_pred), np.nanmax(L_gt))
    ax.plot([lo, hi], [lo, hi], "k--", lw=1, label="y = x")
    xs = np.linspace(lo, hi, 50)
    ax.plot(xs, a * xs + b, "r-", lw=1.6, label=f"fit: slope={a:.3f}")
    ax.set_xlabel("Input $L^*$ (lab_point, after WB/CAT)")
    ax.set_ylabel("Predicted target $L^*$")
    ax.set_title(f"(a) Does it look at input brightness?\nr(pred,in)={r_in:.3f}")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    # (b) pred vs GT
    ax = axes[1]
    ax.scatter(L_gt, L_pred, s=10, alpha=0.45, color="tab:green")
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    ax.set_xlabel("GT target $L^*$")
    ax.set_ylabel("Predicted target $L^*$")
    ax.set_title(f"(b) vs ground truth\nr={r_gt:.3f}, std ratio={std_ratio:.3f}")
    ax.grid(alpha=0.3)

    # (c) 按输入 L* 分箱看预测分布
    ax = axes[2]
    m = np.isfinite(L_in) & np.isfinite(L_pred)
    if m.sum() > 20:
        bins = np.linspace(np.nanmin(L_in[m]), np.nanmax(L_in[m]), 6)
        idx = np.digitize(L_in[m], bins)
        data = [L_pred[m][idx == k] for k in range(1, len(bins))]
        data = [d for d in data if d.size > 0]
        pos = [k for k, d in zip(range(1, len(bins)), [L_pred[m][idx == k] for k in range(1, len(bins))]) if d.size > 0]
        bp = ax.boxplot(data, positions=pos, widths=0.6, showfliers=False, patch_artist=True)
        for patch in bp["boxes"]:
            patch.set_facecolor("tab:orange")
            patch.set_alpha(0.6)
        ax.set_xticks(range(1, len(bins)))
        ax.set_xticklabels([f"{bins[k-1]:.1f}~{bins[k]:.1f}" for k in range(1, len(bins))], fontsize=7)
    ax.set_xlabel("Input $L^*$ bin")
    ax.set_ylabel("Predicted target $L^*$")
    ax.set_title("(c) If flat -> output ignores input")
    ax.grid(alpha=0.3, axis="y")

    fig.suptitle(f"{args.exp_name} | {args.race} | {args.attr} | {args.split} (N={N})", fontsize=11)
    fig.tight_layout()
    png = out_dir / f"diag_{args.exp_name}_{args.race}_{args.attr}.png"
    fig.savefig(png, dpi=150)
    print(f"\nwritten: {png}")
    print(f"written: {out_dir / f'diag_{args.exp_name}_{args.race}_{args.attr}.txt'}")


if __name__ == "__main__":
    main()
