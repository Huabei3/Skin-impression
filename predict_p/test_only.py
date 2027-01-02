"""
单独的测试/推理脚本 —— 加载 best_model.pth 在 test set 上跑评估，输出 xlsx。
支持 multi-head 模式：输出每个属性（10个）的 Overall / PerGroup / RawData sheet。

用法:
  python predict_p/test_only.py --model-variant v3 \
      --rgb-backbone simple_cnn --global-backbone simple_cnn --race SA \
      --multi-head --attributes all \
      --data-root /root/autodl-tmp \
      --gt-excel /root/autodl-tmp/gt/toMax_gt.xlsx \
      --output-root /root/autodl-tmp/deepskin/predict_p/output

输出 xlsx 包含:
  - Params sheet
  - Overall / Overall_{attr} sheet (每个属性)
  - PerGroup / PerGroup_{attr} sheet
  - RawData / RawData_{attr} sheet
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.cuda.amp import autocast

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from predict_p.config import Config
from predict_p.trainer import Trainer
from predict_p.train import (_apply_model_variant_overrides, _apply_race_overrides,
                             _apply_loso_overrides)
from predict_p.metrics import evaluate_scores

logger = logging.getLogger(__name__)

# 10 属性名称（与 train.py 一致）
ALL_ATTRIBUTES = [
    "01Preference", "02Attractiveness", "03Feminine",
    "04Cooperative", "05Youth", "06Healthy",
    "07Fidelity", "08Harmony", "09Fair", "10Ruddy",
]


def _srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """(H,W,3) uint8 sRGB → CIELAB(D65)。"""
    x = rgb.astype(np.float32) / 255.0
    x = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]], dtype=np.float32)
    xyz = x @ m.T
    t = xyz / np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    f = np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16.0 / 116.0)
    return np.stack([116.0 * f[..., 1] - 16.0,
                     500.0 * (f[..., 0] - f[..., 1]),
                     200.0 * (f[..., 1] - f[..., 2])], axis=-1)


def _lab_to_srgb(lab: np.ndarray) -> np.ndarray:
    """CIELAB(D65) → sRGB(0~255)。"""
    fy = (lab[..., 0] + 16.0) / 116.0
    fx = fy + lab[..., 1] / 500.0
    fz = fy - lab[..., 2] / 200.0

    def inv(f):
        return np.where(f ** 3 > 0.008856, f ** 3, (f - 16.0 / 116.0) / 7.787)

    xyz = np.stack([inv(fx) * 0.95047, inv(fy), inv(fz) * 1.08883], axis=-1)
    m_inv = np.linalg.inv(np.array([[0.4124564, 0.3575761, 0.1804375],
                                    [0.2126729, 0.7151522, 0.0721750],
                                    [0.0193339, 0.1191920, 0.9503041]], dtype=np.float32))
    rgb = xyz @ m_inv.T
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb,
                   1.055 * np.power(np.clip(rgb, 0, None), 1 / 2.4) - 0.055)
    return np.clip(rgb * 255.0, 0, 255)


def _render_pred_pics(config: Dict, args, result: Dict, attrs) -> None:
    """--if_render（toMax）：把 global 原图 skin 区渲染到 pred_Lab。

    ori_Lab = fit_table.lab_values(i_point,:)（= result["lab_point"]，不是从像素现求）
    平移量   = pred_Lab − ori_Lab（= 模型输出的 delta）
    mask     = {MASK_ROOT}/{model}{ior}/{scene}.JPG（>0 参与平移）
    输出     = {output_root}/{exp_name}/predict_p_{race}/pred_pics/{name}_{attr}.jpg
               {output_root}/{exp_name}/predict_p_{race}/check_pics/{name}.jpg
    """
    import cv2
    from PIL import Image as _Image

    out_dir = Path(args.output_root) / args.exp_name / f"predict_p_{args.race}"
    pdir, cdir = out_dir / "pred_pics", out_dir / "check_pics"
    pdir.mkdir(parents=True, exist_ok=True)
    cdir.mkdir(parents=True, exist_ok=True)

    meta = result["metadata"]
    centers = result.get("centers")
    lp_all = result.get("lab_point")
    if centers is None or lp_all is None:
        logger.warning("[render] 缺 centers 或 lab_point，跳过")
        return

    dm = {"l": (1, 0, 0), "ab": (0, 1, 1), "lab": (1, 1, 1)}
    dch = str(result.get("lab_delta_channels", "none")).lower()
    dvec = np.array(dm.get(dch, (0, 0, 0)), dtype=np.float32)

    global_root = Path(config.get("GLOBAL_RGB_ROOT", ""))
    mask_root = Path(config.get("MASK_ROOT", "/root/autodl-tmp/mask"))
    limit = int(getattr(args, "render_limit", 0) or 0)
    n = min(limit or len(meta), len(meta))

    n_ok = n_mask = 0
    for i in range(n):
        name = meta[i]["original_name"]
        sp = meta[i]["scene_person"]
        gpath = None
        for ext in (".jpg", ".png", ".jpeg"):
            p = global_root / sp / f"{name}{ext}"
            if p.is_file():
                gpath = p
                break
        if gpath is None:
            continue
        try:
            img = np.asarray(_Image.open(gpath).convert("RGB"))
        except Exception:
            continue

        model, ior, scene = _extract_model_ior_scene(name)
        sel = np.ones(img.shape[:2], dtype=bool)
        for mname in (f"{scene}.JPG", f"{scene}.jpg", f"{scene}.png"):
            mask_p = mask_root / f"{model}{ior}" / mname
            if mask_p.is_file():
                try:
                    msk = np.asarray(_Image.open(mask_p).convert("L"))
                    if msk.shape[:2] != img.shape[:2]:
                        msk = np.asarray(_Image.fromarray(msk).resize(
                            (img.shape[1], img.shape[0]), _Image.NEAREST))
                    sel = msk > 0
                    n_mask += 1
                except Exception:
                    pass
                break

        chk = np.zeros_like(img)
        chk[sel] = img[sel]
        cv2.imwrite(str(cdir / f"{name}.jpg"), chk[:, :, ::-1],
                    [int(cv2.IMWRITE_JPEG_QUALITY), 92])

        lab = _srgb_to_lab(img)
        ori = np.asarray(lp_all[i], dtype=np.float32)
        for ai, an in enumerate(attrs):
            p = np.asarray(centers[i, ai * 3:ai * 3 + 3], dtype=np.float32) + ori * dvec
            if not (np.isfinite(p).all() and np.isfinite(ori).all()):
                continue
            shifted = lab.copy()
            shifted[sel] = lab[sel] + (p - ori)
            rgb = _lab_to_srgb(shifted).astype(np.uint8)
            cv2.imwrite(str(pdir / f"{name}_{an}.jpg"), rgb[:, :, ::-1],
                        [int(cv2.IMWRITE_JPEG_QUALITY), 92])
            n_ok += 1

    logger.info(f"[render] {n_ok} 张 pred_pics（{n_mask}/{n} 命中 mask）-> {pdir}")


def _extract_model_ior_scene(original_name: str) -> tuple:
    s = str(original_name)
    parts = s.rsplit("_", 1)
    prefix = parts[0] if len(parts) == 2 and parts[1].isdigit() else s
    if len(prefix) >= 4:
        model = prefix[:3]
        ior = prefix[3]
        scene = prefix[4:] if len(prefix) > 4 else ""
    else:
        model = prefix; ior = ""; scene = ""
    return model, ior, scene


def _maybe_normalize_target_score(target_score: torch.Tensor) -> torch.Tensor:
    if target_score.max() > 1.5:
        return target_score / 10.0
    return target_score


def load_per_attribute_gt(gt_dir: str) -> tuple:
    """
    从 toMax_gt_{attr}.xlsx 加载每个属性的 GT 分数和 Lab 中心。
    返回: (name_to_scores, name_to_lab)
      - name_to_scores: {original_name: {attr_name: score}}
      - name_to_lab:    {original_name: {attr_name: (L, a, b)}}
    """
    gt_dir = Path(gt_dir)
    name_to_scores: Dict[str, Dict[str, float]] = {}
    name_to_lab: Dict[str, Dict[str, tuple]] = {}

    for attr in ALL_ATTRIBUTES:
        fpath = gt_dir / f"toMax_gt_{attr}.xlsx"
        if not fpath.exists():
            logger.warning(f"Per-attribute GT file not found: {fpath}")
            continue
        xls = pd.ExcelFile(fpath)
        total = 0
        for sheet_name in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet_name, header=0)
            if df.shape[1] < 5:
                continue
            for _, row in df.iterrows():
                name = str(row.iloc[0]).strip()
                try:
                    score = float(row.iloc[1])
                    L = float(row.iloc[2]); a = float(row.iloc[3]); b = float(row.iloc[4])
                except (ValueError, TypeError):
                    continue
                if name not in name_to_scores:
                    name_to_scores[name] = {}
                    name_to_lab[name] = {}
                name_to_scores[name][attr] = score
                # (50,0,0) = placeholder → NaN
                if abs(L-50)<0.01 and abs(a)<0.01 and abs(b)<0.01:
                    L=a=b=np.nan
                # P0 修正（审计 2026-12-21）：与 dataset.py 一致 —— 07Fidelity 中
                #   「score 缺失 且 |L*−50|<0.01」的行（1386 行，a*/b* 为复制值）中心也置 NaN。
                elif attr == "07Fidelity" and not np.isfinite(score) and abs(L - 50.0) < 0.01:
                    L=a=b=np.nan
                name_to_lab[name][attr] = (L, a, b)
                total += 1
        logger.info(f"  [{attr}] {total} scores from {len(xls.sheet_names)} sheets")

    return name_to_scores, name_to_lab


def _detect_ckpt_fusion_type(ckpt_path) -> Optional[str]:
    """Peek at checkpoint keys to detect which ABLATION_FUSION_TYPE was used during training.

    Returns 'concat' if concat_mlp keys present, None otherwise (gated / se_gated / cross_attn all use same face_proj+global_proj pattern).
    """
    ckpt_path = Path(ckpt_path)
    if not ckpt_path.exists():
        return None
    try:
        ckpt = torch.load(ckpt_path, map_location="cpu")
        msd = ckpt.get("model_state_dict", {})
        if any("concat_mlp" in k for k in msd):
            return "concat"
        return None
    except Exception:
        return None


def _detect_ckpt_face_only(ckpt_path) -> bool:
    """Peek at checkpoint keys to detect if it was trained as face_only (no global_stream / fusion weights).

    Returns True if checkpoint contains face_stream keys but zero global_stream / fusion keys.
    """
    ckpt_path = Path(ckpt_path)
    if not ckpt_path.exists():
        return False
    try:
        ckpt = torch.load(ckpt_path, map_location="cpu")
        msd = ckpt.get("model_state_dict", {})
        has_face = any(k.startswith("face_stream.") for k in msd)
        has_global = any(k.startswith("global_stream.") for k in msd)
        has_fusion = any(k.startswith("fusion.") for k in msd)
        return has_face and not has_global and not has_fusion
    except Exception:
        return False


def load_exact(model, config, path):
    from predict_p.b1_options import require_match
    if not path.is_file():
        raise FileNotFoundError(path)
    ck = torch.load(path, map_location="cpu", weights_only=True)
    saved = ck.get("config", {})
    require_match(config, ck)
    if bool(saved.get("FORMAL")) != bool(config.get("FORMAL")):
        raise ValueError("Use --formal for formal checkpoints only")
    if config.get("FORMAL"):
        if not ck.get("is_best") or ck.get("formal_epoch") != 1:
            raise ValueError("Formal evaluation requires a selected best")
        for key, value in saved.items():
            if key not in EVAL_OVERRIDES and config.get(key) != value:
                raise ValueError(f"Checkpoint mismatch: {key}")
    for key in ("ATTRIBUTE_HEAD_NAMES", "MODEL_VARIANT", "MULTI_HEAD", "LAB_DELTA_CHANNELS"):
        if key in saved and saved[key] != config.get(key):
            raise ValueError(f"Checkpoint mismatch: {key}")
    sd = ck["model_state_dict"]
    current = model.state_dict()
    if current.keys() != sd.keys():
        raise ValueError(f"Weight keys differ: missing={sorted(current.keys()-sd.keys())[:6]}, "
                         f"unexpected={sorted(sd.keys()-current.keys())[:6]}")
    for key, tensor in sd.items():
        ref = current[key]
        if tensor.shape != ref.shape or tensor.dtype != ref.dtype or not torch.isfinite(tensor).all():
            raise ValueError(f"Invalid weight: {key}")
    model.load_state_dict(sd, strict=True)


EVAL_OVERRIDES = {"OUTPUT_DIR", "OUTPUT_ROOT", "RESULT_DIR", "LOG_DIR", "CHECKPOINT_DIR",
                  "SPLIT_EXPORT_PATH", "DATALOADER", "LOGGING", "LOCKED_EVAL_ONLY"}


def formal_eval(args):
    """Use the exact recorded training configuration. No architecture guessing."""
    import tempfile
    from predict_p.gt import resolve_gt
    from predict_p.data.phase1 import Phase1, cache_version
    if not args.resume or args.split == "train":
        raise ValueError("--formal requires --resume PATH/best_model.pth and val or test")
    allowed = {"--formal", "--resume", "--output-root", "--split", "--num-workers"}
    for token in sys.argv[1:]:
        if token.startswith("--") and token.partition("=")[0] not in allowed:
            raise ValueError(f"{token}: formal evaluation reads training options from the checkpoint")
    path = Path(args.resume).resolve(strict=True)
    ck = torch.load(path, map_location="cpu", weights_only=True)
    cfg = ck["config"]
    if not cfg.get("FORMAL") or not ck.get("is_best") or path.name != "best_model.pth":
        raise ValueError("Expected a formal best_model.pth")
    del ck
    from predict_p.formal import verify_eval
    verify_eval(path, cfg)
    resolve_gt(cfg, attributes=cfg["ATTRIBUTE_GT_DIR"], formal=True)
    if cfg.get("B1_SHA") and cfg["B1_CACHE_VERSION"] != cache_version():
        raise ValueError("B1 preprocessing version changed")
    if cfg.get("B1_SHA") and Phase1(cfg["PHASE1_DIR"], cfg["PRIOR_COLOR_ADAPTER"]).sha != cfg["B1_SHA"]:
        raise ValueError("B1 assets changed")
    train_dir = Path(cfg["OUTPUT_DIR"]).resolve()
    root = Path(args.output_root or (train_dir.parent / "evaluations")).resolve()
    if root.is_relative_to(train_dir) or root.is_relative_to(path.parent.parent):
        raise ValueError("Keep inference artifacts outside the training run")
    root.mkdir(exist_ok=True, parents=True)
    dest = Path(tempfile.mkdtemp(prefix=f"{train_dir.name}_{args.split}_", dir=root))
    cfg.update(OUTPUT_ROOT=str(root), OUTPUT_DIR=str(dest), RESULT_DIR=str(dest/"results"),
               LOG_DIR=str(dest/"logs"), CHECKPOINT_DIR=str(dest/"checkpoints"),
               LOGGING={"tensorboard":False}, SPLIT_EXPORT_PATH=None, LOCKED_EVAL_ONLY=True,
               DATALOADER=dict(cfg["DATALOADER"], num_workers=args.num_workers))
    args.model_variant, args.multi_head, args.attributes = "v3", True, ",".join(ALL_ATTRIBUTES)
    args.gt_excel, args.output_root = cfg["GT_EXCEL_PATH"], str(dest)
    args.data_root = str(Path(cfg["GLOBAL_RGB_ROOT"]).parent)
    args.rgb_backbone = cfg["MODEL"]["face_stream"]["rgb_backbone"]
    args.global_backbone = cfg["MODEL"]["global_stream"]["backbone"]
    args.race = cfg.get("RACE", train_dir.name)
    return cfg


def run_test_with_metadata(trainer: Trainer, ckpt_path: str = None, split: str = "test") -> Dict:
    """
    跑推理。multi-head 时保留全部 10 列预测。
    """
    if ckpt_path is not None:
        ckpt_path = Path(ckpt_path)
    else:
        ckpt_path = Path(trainer.config["CHECKPOINT_DIR"]) / "best_model.pth"

    if ckpt_path.is_dir():
        ckpt_path = ckpt_path / "best_model.pth"
    load_exact(trainer.model, trainer.config, ckpt_path)
    trainer.model.eval()

    split = split.lower().strip()
    if split == "train":
        loader = trainer.train_loader
    elif split == "val":
        loader = trainer.val_loader
    else:
        loader = trainer.test_loader
    logger.info(f"Running inference on {split} set ({len(loader.dataset)} samples)")

    if split == "train":
        # No shuffling, dropped rows or stochastic training transforms in exported inference.
        import copy
        ds = copy.copy(loader.dataset)
        ds.split, ds.transform = "test", trainer.test_loader.dataset.transform
        loader = torch.utils.data.DataLoader(ds, batch_size=loader.batch_size, shuffle=False)
    all_pred = []
    all_centers = []  # A9
    all_meta = []
    has_centers = False
    scaler_ctx = autocast() if trainer.scaler else torch.no_grad()

    with torch.no_grad():
        for batch in loader:
            face_rgb = batch["face_rgb"].to(trainer.device, non_blocking=True)
            global_rgb = batch.get("global_rgb", face_rgb).to(trainer.device, non_blocking=True)
            stat_features = batch.get("stat_features", None)
            if stat_features is not None:
                stat_features = stat_features.to(trainer.device, non_blocking=True)
            face_uv = None
            if str(trainer.config.get("MODEL_VARIANT", "v1")).lower().strip() != "v3":
                face_uv = batch["face_uv"].to(trainer.device, non_blocking=True)
            # A13/A14/A15: lab_values(i_point,:)
            lab_point = batch.get("lab_point", None)
            if lab_point is not None:
                lab_point = torch.nan_to_num(lab_point.to(trainer.device, non_blocking=True), nan=0.0)

            with scaler_ctx:
                model_out = trainer.model(face_rgb, face_uv, global_rgb,
                                          stat_features=stat_features, lab_point=lab_point,
                                          skin_mask=trainer._get_skin_mask_from_batch(batch))

            # A9: handle tuple (scores, centers)
            if isinstance(model_out, tuple):
                pred_logits, pred_centers = model_out
                has_centers = True
                all_centers.append(pred_centers.cpu())
            else:
                pred_logits = model_out

            if not torch.isfinite(pred_logits).all() or (has_centers and not torch.isfinite(pred_centers).all()):
                raise FloatingPointError("Non-finite prediction")
            all_pred.append(torch.sigmoid(pred_logits).cpu())

    # 从 loader.dataset 收集 metadata
    items = loader.dataset.data_items
    for item in items:
        all_meta.append({
            "original_name": str(item.get("original_name", "")),
            "scene_person": str(item.get("scene_person", "")),
        })

    ps = torch.cat(all_pred, dim=0).numpy()
    n = ps.shape[0]
    if n != len(all_meta) or len({r["original_name"] for r in all_meta}) != n:
        raise ValueError("Expected exactly one prediction per image")
    if trainer.config.get("FORMAL") and ps.shape != (n, len(ALL_ATTRIBUTES)):
        raise ValueError("Unexpected head count")

    result = {"predictions": ps, "metadata": all_meta}
    if has_centers:
        cs = torch.cat(all_centers, dim=0).numpy()[:n]  # (N, 3*10)
        result["centers"] = cs
    # A13/A14/A15: 报告端需要 lab_values 才能把 delta 还原成 lab_center，
    # 同时也是 RawData 里的 ori_Lab 列 —— 所以只要有就存，不再依赖 delta 开关
    if has_centers and any("lab_point" in it for it in items):
        result["lab_point"] = np.array(
            [it.get("lab_point", (np.nan,) * 3) for it in items], dtype=np.float32)[:n]
        result["lab_delta_channels"] = str(trainer.config.get("LAB_DELTA_CHANNELS", "none")).lower()
    return result


def compute_metrics_for_column(pred_col: np.ndarray, tgt_col: np.ndarray) -> Dict[str, float]:
    """对单列 pred/tgt 计算指标。移除 NaN GT。"""
    mask = np.isfinite(tgt_col)
    if not mask.any():
        return {"mae": float("nan"), "rmse": float("nan"), "r2": float("nan"),
                "pearson_r": float("nan")}
    p = pred_col[mask]
    t = tgt_col[mask]
    return evaluate_scores(p, t)


def compute_deltae_ciede2000(lab_pred: np.ndarray, lab_gt: np.ndarray) -> np.ndarray:
    """
    Compute CIEDE2000 between predicted and GT Lab values.
    lab_pred: (N, 3) or list of (L,a,b) — predicted
    lab_gt:   (N, 3) or list of (L,a,b) — ground truth
    Returns: (N,) array of deltaE2000 values, NaN where GT is invalid.
    """
    try:
        from skimage.color import deltaE_ciede2000
    except ImportError:
        # Fallback: simple Euclidean deltaE
        dL = lab_pred[:, 0] - lab_gt[:, 0]
        da = lab_pred[:, 1] - lab_gt[:, 1]
        db = lab_pred[:, 2] - lab_gt[:, 2]
        return np.sqrt(dL**2 + da**2 + db**2)
    lab_pred = np.atleast_2d(lab_pred)
    lab_gt = np.atleast_2d(lab_gt)
    if lab_pred.shape != lab_gt.shape:
        raise ValueError(f"Shape mismatch: pred {lab_pred.shape}, gt {lab_gt.shape}")
    de = np.full(lab_pred.shape[0], np.nan)
    for i in range(lab_pred.shape[0]):
        if np.isfinite(lab_gt[i]).all():
            de[i] = deltaE_ciede2000(lab_pred[i], lab_gt[i])
    return de


def write_deltae_sheets(wb, suffix, pred_lab_arr, gt_lab_arr, metadata, header_font, header_fill, thin_border):
    """Add deltaE2000 Overall + PerGroup + RawData sheets."""
    import openpyxl as xl

    de = compute_deltae_ciede2000(pred_lab_arr, gt_lab_arr)
    valid = np.isfinite(de)
    if not valid.any():
        return

    def write_header(ws, headers, row=1):
        for ci, h in enumerate(headers, 1):
            c = ws.cell(row=row, column=ci, value=h)
            c.font = header_font; c.fill = header_fill; c.border = thin_border

    # Overall deltaE
    ws_o = wb.create_sheet(f"DeltaE{suffix}")
    de_mean = np.mean(de[valid])
    de_med = np.median(de[valid])
    de_max = np.max(de[valid])
    de_min = np.min(de[valid])
    write_header(ws_o, ["Metric", "Value"])
    # A13/A14/A15: 分通道指标（判断 L / a / b 各自该不该用 delta 的直接依据）
    lab_ok = np.isfinite(pred_lab_arr).all(axis=1) & np.isfinite(gt_lab_arr).all(axis=1)
    ch_stats = []
    for cj, cname in enumerate(["L", "a", "b"]):
        p_ch = pred_lab_arr[lab_ok, cj]
        g_ch = gt_lab_arr[lab_ok, cj]
        ch_stats += [
            (f"MAE_{cname}", float(np.mean(np.abs(p_ch - g_ch))) if p_ch.size else float("nan")),
            (f"bias_{cname}", float(np.mean(p_ch - g_ch)) if p_ch.size else float("nan")),
            (f"r_{cname}", float(np.corrcoef(p_ch, g_ch)[0, 1]) if p_ch.size > 2 and np.ptp(p_ch) and np.ptp(g_ch) else float("nan")),
        ]
    for ri, (k, v) in enumerate([("mean_DE2000", de_mean), ("median_DE2000", de_med),
                                  ("max_DE2000", de_max), ("min_DE2000", de_min),
                                  ("n_valid", int(valid.sum())), ("n_total", len(de))] + ch_stats, 2):
        ws_o.cell(row=ri, column=1, value=k).border = thin_border
        ws_o.cell(row=ri, column=2, value=round(v, 6) if isinstance(v, float) else v).border = thin_border
    ws_o.column_dimensions["A"].width = 20
    ws_o.column_dimensions["B"].width = 16

    # PerGroup deltaE
    group_title = f"DeltaE_PerGroup{suffix}"
    ws_p = wb.create_sheet(group_title if len(group_title) <= 31 else f"DE_PerGroup{suffix}")
    write_header(ws_p, ["Model", "iOr", "Scene", "n_samples", "mean_DE2000"])
    groups = {}
    for i, meta in enumerate(metadata):
        if not np.isfinite(de[i]):
            continue
        model, ior, scene = _extract_model_ior_scene(meta["original_name"])
        key = f"{model}_{ior}_{scene}"
        if key not in groups:
            groups[key] = {"model": model, "ior": ior, "scene": scene, "de": []}
        groups[key]["de"].append(de[i])
    for ri, (key, g) in enumerate(sorted(groups.items()), 2):
        ws_p.cell(row=ri, column=1, value=g["model"]).border = thin_border
        ws_p.cell(row=ri, column=2, value=g["ior"]).border = thin_border
        ws_p.cell(row=ri, column=3, value=g["scene"]).border = thin_border
        ws_p.cell(row=ri, column=4, value=len(g["de"])).border = thin_border
        ws_p.cell(row=ri, column=5, value=round(np.mean(g["de"]), 6)).border = thin_border
    for i, w in enumerate([8, 6, 10, 10, 14], 1):
        ws_p.column_dimensions[xl.utils.get_column_letter(i)].width = w

    # RawData deltaE
    raw_title = f"DeltaE_RawData{suffix}"
    ws_r = wb.create_sheet(raw_title if len(raw_title) <= 31 else f"DE_RawData{suffix}")
    write_header(ws_r, ["original_name", "scene_person", "model", "ior", "scene", "DE2000"])
    for ri, (meta, d) in enumerate(zip(metadata, de), 2):
        model, ior, scene = _extract_model_ior_scene(meta["original_name"])
        row_data = [meta["original_name"], meta["scene_person"], model, ior, scene,
                    round(float(d), 6) if np.isfinite(d) else "N/A"]
        for ci, val in enumerate(row_data, 1):
            ws_r.cell(row=ri, column=ci, value=val).border = thin_border
    for i, w in enumerate([28, 16, 8, 6, 10, 14], 1):
        ws_r.column_dimensions[xl.utils.get_column_letter(i)].width = w
    ws_r.freeze_panes = "A2"


def compute_per_group_pearson(ps: np.ndarray, ts: np.ndarray, metadata: list) -> List[Dict]:
    groups: Dict[str, Dict] = {}
    for i, meta in enumerate(metadata):
        if not np.isfinite(ts[i]):
            continue
        model, ior, scene = _extract_model_ior_scene(meta["original_name"])
        key = f"{model}_{ior}_{scene}"
        if key not in groups:
            groups[key] = {"model": model, "ior": ior, "scene": scene, "pred": [], "tgt": []}
        groups[key]["pred"].append(float(ps[i]))
        groups[key]["tgt"].append(float(ts[i]))

    results = []
    for key in sorted(groups.keys()):
        g = groups[key]
        pa, ta = np.array(g["pred"]), np.array(g["tgt"])
        n = len(pa)
        pearson_r = float(np.corrcoef(pa, ta)[0, 1]) if n > 1 and np.ptp(pa) and np.ptp(ta) else float("nan")
        mae = float(np.mean(np.abs(pa - ta))) if n > 0 else float("nan")
        results.append({"model": g["model"], "ior": g["ior"], "scene": g["scene"],
                         "n_samples": n, "pearson_r": pearson_r, "mae": mae})
    return results


def export_to_xlsx(
    output_path: str,
    args: argparse.Namespace,
    result: Dict,
    per_attr_gt: Optional[Dict[str, Dict[str, float]]] = None,
    per_attr_lab: Optional[Dict[str, Dict[str, tuple]]] = None,
    untrained_heads: Optional[List[str]] = None,
) -> None:
    """导出 xlsx，multi-head 时每属性独立 sheet。

    F34: untrained_heads（F30 识别出的、从未获得梯度的 head）的 Overall 指标
    不写随机权重算出来的数字，统一写 "N/A (untrained)"。
    """
    import openpyxl as xl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    wb = xl.Workbook()
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(left=Side(style="thin"), right=Side(style="thin"),
                          top=Side(style="thin"), bottom=Side(style="thin"))

    def write_header(ws, headers, row=1):
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col_idx, value=h)
            cell.font = header_font; cell.fill = header_fill
            cell.alignment = header_align; cell.border = thin_border

    def write_overall_sheet(ws, metrics):
        write_header(ws, ["Metric", "Value"])
        for r, (k, v) in enumerate(metrics.items(), 2):
            ws.cell(row=r, column=1, value=k).border = thin_border
            ws.cell(row=r, column=2,
                    value=round(v, 6) if isinstance(v, float) else v).border = thin_border
        ws.column_dimensions["A"].width = 24
        ws.column_dimensions["B"].width = 16

    def write_pergroup_sheet(ws, per_group):
        headers = ["Model", "iOr", "Scene", "n_samples", "Pearson_r", "MAE"]
        write_header(ws, headers)
        for r, g in enumerate(per_group, 2):
            ws.cell(row=r, column=1, value=g["model"]).border = thin_border
            ws.cell(row=r, column=2, value=g["ior"]).border = thin_border
            ws.cell(row=r, column=3, value=g["scene"]).border = thin_border
            ws.cell(row=r, column=4, value=g["n_samples"]).border = thin_border
            ws.cell(row=r, column=5,
                    value=round(g["pearson_r"], 6) if not np.isnan(g["pearson_r"]) else "N/A").border = thin_border
            ws.cell(row=r, column=6,
                    value=round(g["mae"], 6) if not np.isnan(g["mae"]) else "N/A").border = thin_border
        for i, w in enumerate([8, 6, 10, 10, 12, 12], 1):
            ws.column_dimensions[xl.utils.get_column_letter(i)].width = w

    def write_rawdata_sheet(ws, metadata, preds, tgts,
                            pred_lab=None, ori_lab=None, tgt_lab=None):
        headers = ["original_name", "scene_person", "model", "ior", "scene", "pred", "target", "abs_error"]
        # A13 修正: 追加 Lab 相关列
        #   pred_L/a/b | ori_L/a/b, de00_ori | target_L/a/b, de00_target
        lab_heads = ["pred_L", "pred_a", "pred_b",
                     "ori_L", "ori_a", "ori_b", "de00_ori",
                     "target_L", "target_a", "target_b", "de00_target"]
        if pred_lab is not None:
            headers = headers + lab_heads
        write_header(ws, headers)

        def _de00(a, b):
            try:
                return float(compute_deltae_ciede2000(
                    np.asarray([a], dtype=float), np.asarray([b], dtype=float))[0])
            except Exception:
                return float("nan")

        for r, (meta, pred, tgt) in enumerate(zip(metadata, preds, tgts), 2):
            model, ior, scene = _extract_model_ior_scene(meta["original_name"])
            err = abs(float(pred) - float(tgt)) if np.isfinite(tgt) else float("nan")
            row_data = [meta["original_name"], meta["scene_person"], model, ior, scene,
                        round(float(pred), 6), round(float(tgt), 6),
                        round(err, 6) if np.isfinite(err) else "N/A"]
            if pred_lab is not None:
                p = np.asarray(pred_lab[r - 2], dtype=float)
                o = np.asarray(ori_lab[r - 2], dtype=float) if ori_lab is not None else None
                t = np.asarray(tgt_lab[r - 2], dtype=float) if tgt_lab is not None else None
                row_data += [round(float(v), 4) if np.isfinite(v) else None for v in p]
                row_data += ([round(float(v), 4) if np.isfinite(v) else None for v in o]
                             if o is not None else [None] * 3)
                d_ori = _de00(o, p) if o is not None and np.isfinite(o).all() and np.isfinite(p).all() else float("nan")
                row_data.append(round(d_ori, 4) if np.isfinite(d_ori) else None)
                row_data += ([round(float(v), 4) if np.isfinite(v) else None for v in t]
                             if t is not None else [None] * 3)
                d_tgt = _de00(t, p) if t is not None and np.isfinite(t).all() and np.isfinite(p).all() else float("nan")
                row_data.append(round(d_tgt, 4) if np.isfinite(d_tgt) else None)
            for ci, val in enumerate(row_data, 1):
                ws.cell(row=r, column=ci, value=val).border = thin_border
        widths = [28, 16, 8, 6, 10, 12, 12, 12] + [10] * (len(headers) - 8)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[xl.utils.get_column_letter(i)].width = w
        ws.freeze_panes = "A2"

    ps = result["predictions"]  # (N, C) or (N,)
    metadata = result["metadata"]

    is_multi = ps.ndim == 2 and ps.shape[1] > 1
    attrs = ALL_ATTRIBUTES if is_multi else ["01Preference"]

    # ===== Params =====
    ws1 = wb.active; ws1.title = "Params"
    ws1.cell(row=1, column=1, value="Parameter").font = header_font
    ws1.cell(row=1, column=1).fill = header_fill
    ws1.cell(row=1, column=2, value="Value").font = header_font
    ws1.cell(row=1, column=2).fill = header_fill
    param_items = [
        ("checkpoint", getattr(args, "resume", None)),
        ("model_variant", getattr(args, "model_variant", None) or "v1"),
        ("rgb_backbone", getattr(args, "rgb_backbone", None) or "simple_cnn"),
        ("global_backbone", getattr(args, "global_backbone", None) or "simple_cnn"),
        ("race", getattr(args, "race", None) or "N/A"),
        ("split", getattr(args, "split", "test")),
        ("multi_head", bool(getattr(args, "multi_head", False))),
        ("attributes", getattr(args, "attributes", None) or "N/A"),
        ("data_root", getattr(args, "data_root", None) or "N/A"),
        ("gt_excel", getattr(args, "gt_excel", None) or "N/A"),
        ("output_root", getattr(args, "output_root", None) or "N/A"),
    ]
    for r, (k, v) in enumerate(param_items, 2):
        ws1.cell(row=r, column=1, value=k).border = thin_border
        ws1.cell(row=r, column=2, value=str(v)).border = thin_border
    ws1.column_dimensions["A"].width = 20
    ws1.column_dimensions["B"].width = 50

    # ===== Per-attribute sheets =====
    has_centers = "centers" in result and per_attr_lab is not None
    for col_idx, attr in enumerate(attrs):
        suffix = f"_{attr}"
        pred_col = ps[:, col_idx] if is_multi else ps.flatten()

        # Load GT score for this attribute
        # 7.3: 单头也要按图名取真实 GT —— 旧代码 `per_attr_gt and is_multi` 会让
        #      Overall_01Preference 等属性页在单头时全是 NaN（审计复核指出）。
        tgt_col = np.full(len(metadata), np.nan)
        if per_attr_gt:
            for i, meta in enumerate(metadata):
                name = meta["original_name"]
                tgt_col[i] = per_attr_gt.get(name, {}).get(attr, np.nan)

        # Compute metrics
        _dead = set(untrained_heads or [])
        if attr in _dead:
            # F34: 该 head 权重停在随机初始化，指标无意义
            metrics = {"pearson_r": "N/A", "rmse": "N/A", "mae": "N/A",
                       "srcc": "N/A", "note": "N/A (untrained head, no gradient in train)"}
            per_group = []
        else:
            metrics = compute_metrics_for_column(pred_col, tgt_col)
            per_group = compute_per_group_pearson(pred_col, tgt_col, metadata)
        write_overall_sheet(wb.create_sheet(f"Overall{suffix}"), metrics)
        write_pergroup_sheet(wb.create_sheet(f"PerGroup{suffix}"), per_group)

        # ---- Lab 三件套：pred / ori / target（RawData 与 DeltaE 共用，先算）----
        pred_lab = ori_lab = gt_lab = None
        if has_centers and attr not in _dead:
            centers = result["centers"]  # (N, 3*C)
            c_start = col_idx * 3
            pred_lab = centers[:, c_start:c_start + 3].copy()  # (N, 3) delta 或 raw
            if "lab_point" in result:
                # lab_predict = delta + lab_values(i_point,:)（按通道）
                _dm = {"l": (1, 0, 0), "ab": (0, 1, 1), "lab": (1, 1, 1)}
                _ch = str(result.get("lab_delta_channels", "none")).lower()
                _mask = np.array(_dm.get(_ch, (0, 0, 0)), dtype=np.float32)
                ori_lab = np.asarray(result["lab_point"], dtype=np.float32)
                pred_lab = pred_lab + ori_lab * _mask
            gt_lab = np.full((len(metadata), 3), np.nan)
            for i, meta in enumerate(metadata):
                name = meta["original_name"]
                lab = per_attr_lab.get(name, {}).get(attr, (np.nan, np.nan, np.nan))
                gt_lab[i] = lab

        write_rawdata_sheet(wb.create_sheet(f"RawData{suffix}"), metadata,
                            pred_col.tolist(), tgt_col.tolist(),
                            pred_lab=pred_lab, ori_lab=ori_lab, tgt_lab=gt_lab)

        # deltaE2000 sheets (A9/A10/A13/A14/A15)
        if has_centers and attr not in _dead:
            write_deltae_sheets(wb, suffix, pred_lab, gt_lab, metadata,
                                header_font, header_fill, thin_border)

    # ===== Legacy aggregate sheets (first attr only, for backward compat) =====
    pred0 = ps[:, 0] if is_multi else ps.flatten()
    tgt0 = np.full(len(metadata), np.nan)
    if per_attr_gt:
        # 7.3: 单头也必须按图名取真实 GT（旧代码 `tgt0 = pred0` 会让单头 r=1、RMSE=0）
        for i, meta in enumerate(metadata):
            tgt0[i] = per_attr_gt.get(meta["original_name"], {}).get(attrs[0], np.nan)

    write_overall_sheet(wb.create_sheet("Overall"),
                        compute_metrics_for_column(pred0, tgt0))
    write_pergroup_sheet(wb.create_sheet("PerGroup"),
                         compute_per_group_pearson(pred0, tgt0, metadata))
    write_rawdata_sheet(wb.create_sheet("RawData"), metadata,
                        pred0.tolist(), tgt0.tolist())

    # Save
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    logger.info(f"Results exported to: {output_path}")


def _read_ckpt_attributes(resume: str | None) -> list | None:
    """F13: 从 checkpoint 的 config 里读 ATTRIBUTE_HEAD_NAMES（读不到返回 None）。"""
    if not resume:
        return None
    p = Path(resume)
    if p.is_dir():
        p = p / "best_model.pth"
    if not p.is_file():
        return None
    try:
        ck = torch.load(str(p), map_location="cpu")
    except Exception:  # noqa: BLE001
        return None
    names = (ck.get("config") or {}).get("ATTRIBUTE_HEAD_NAMES")
    return list(names) if names else None


def main():
    parser = argparse.ArgumentParser(description="Test-only inference with per-attribute export")
    parser.add_argument("--model-variant", choices=["v1", "v2", "v3"], default=None)
    parser.add_argument("--rgb-backbone",
                        choices=["simple_cnn", "resnet50", "efficientnet_b0",
                                 "mobilenet_v3_small", "mobilenet_v3_large",
                                 "vit_b_16", "swin_t", "clip_vit_b32"], default=None)
    parser.add_argument("--global-backbone",
                        choices=["simple_cnn", "mobilenet_v3_small", "mobilenet_v3_large",
                                 "efficientnet_b0"], default=None)
    parser.add_argument("--freeze-backbone", action="store_true", default=False)
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument("--race", choices=["CA", "AS", "SA", "AF"], default=None)
    parser.add_argument("--split-mode", choices=["legacy", "loso", "loso_strict"], default="legacy")
    parser.add_argument("--fold-model", type=str, default=None)
    parser.add_argument("--inner-fold", type=str, default=None,
                        help="7.4: loso_strict 时用于内层验证的训练身份")
    parser.add_argument("--holdout-scene", type=str, default="rs02")
    parser.add_argument("--split", choices=["train", "val", "test"], default="test")
    parser.add_argument("--data-root", type=str, default=None)
    parser.add_argument("--gt-excel", type=str, default=None)
    parser.add_argument("--attribute-gt-dir", type=str, default=None,
                        help="F41: 分属性 GT 目录（toMax_gt_{attr}.xlsx）。"
                             "缺省时按 data_root/gt 或 gt_excel 同目录推导，与 train.py 一致。")
    parser.add_argument("--output-root", type=str, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--resume", type=str, default=None)
    parser.add_argument("--ablation-face-only", action="store_true", default=False)
    parser.add_argument("--ablation-fusion-type", type=str,
                        choices=["gated", "concat", "se_gated", "cross_attn", "true_cross_attn"], default=None)
    parser.add_argument("--ablation-stat-stream", action="store_true", default=False)
    parser.add_argument("--ablation-lab-center", action="store_true", default=False)
    parser.add_argument("--ablation-lab-vec", action="store_true", default=False,
                        help="A13/A14/A15: 额外输入 fit_table.lab_values(i_point,:)")
    parser.add_argument("--lab-point-csv", type=str, nargs="?",
                        const="/root/autodl-tmp/peggy/lab_point_by_name.csv",
                        default=None,
                        help="gen_lab_point_csv.py 生成的 lab_point_by_name.csv"
                             "（省略或留空时用默认路径）")
    parser.add_argument("--ablation-delta-lab", action="store_true", default=False,
                        help="A13/A14: center 头回归 delta = lab_center - lab_values，报告时加回")
    parser.add_argument("--lab-delta-channels", type=str, default=None,
                        choices=["none", "L", "ab", "Lab"])
    parser.add_argument("--lab-delta-scale", type=str, default=None,
                        help="按通道归一化尺度，如 '2,8,10'（raw 通道仍用 128）")
    parser.add_argument("--ablation-loss-type", type=str, choices=["mse", "bce_smooth_l1"], default=None)
    parser.add_argument("--multi-head", action="store_true", default=False)
    # F13: 训练侧有 --model-backbone {sit}，推理侧原先缺失 ⇒ SIT ckpt 无法复现
    parser.add_argument("--model-backbone", choices=["", "sit"], default=None,
                        help="'' = 原始双流；'sit' = Scale-Interaction Transformer（须与训练一致）")
    parser.add_argument("--attributes", type=str, default=None)
    parser.add_argument("--exp-name", type=str, default=None)
    parser.add_argument("--if_render", action="store_true", default=False,
                        help="额外输出 pred_pics（global 图 skin 区渲染到 pred_Lab）与 check_pics（global×mask）")
    parser.add_argument("--render-limit", type=int, default=0, help="只渲染前 N 张（0=全部）")
    parser.add_argument("--mask-root", type=str, default="/root/autodl-tmp/mask",
                        help="{model}{ior}/{scene}.JPG 形式的 skin mask 根目录")
    from predict_p.b1_options import add_options, configure
    add_options(parser)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, force=True)
    config = formal_eval(args) if args.formal else legacy_config(args)
    evaluate_config(args, config)


def legacy_config(args):
    from predict_p.b1_options import configure
    config = Config.get_config_dict()
    if args.data_root:
        dr = Path(args.data_root)
        config["FACE_RGB_ROOT"] = str(dr / "rendered_face")
        config["FACE_UV_ROOT"] = str(dr / "rendered_face_uv")
        config["GLOBAL_RGB_ROOT"] = str(dr / "rendered_2max")
        # 样本清单：优先 toMax_gt.xlsx（现用），退回旧命名 Preference_non_model_gt.xlsx
        _gt_cands = [dr / "gt" / "toMax_gt.xlsx",
                     dr / "gt" / "Preference_non_model_gt.xlsx"]
        config["GT_EXCEL_PATH"] = str(next((p for p in _gt_cands if p.is_file()), _gt_cands[0]))
    if args.gt_excel:
        config["GT_EXCEL_PATH"] = str(Path(args.gt_excel))
    if args.output_root:
        config["OUTPUT_ROOT"] = str(Path(args.output_root))
    if args.model_variant:
        config["MODEL_VARIANT"] = args.model_variant
    if args.rgb_backbone:
        config["MODEL"]["face_stream"]["rgb_backbone"] = args.rgb_backbone
        if args.rgb_backbone == "simple_cnn":
            config["MODEL"]["face_stream"]["rgb_pretrained"] = False
    if args.global_backbone:
        config["MODEL"]["global_stream"]["backbone"] = args.global_backbone
        if args.global_backbone == "simple_cnn":
            config["MODEL"]["global_stream"]["pretrained"] = False
    if bool(args.freeze_backbone):
        config["MODEL"]["face_stream"]["freeze_backbone"] = True
    else:
        fb = str(config["MODEL"]["face_stream"].get("rgb_backbone", ""))
        config["MODEL"]["face_stream"]["freeze_backbone"] = fb in ("vit_b_16", "swin_t", "clip_vit_b32")
    if bool(args.ablation_face_only):
        config["ABLATION_FACE_ONLY"] = True
    if args.ablation_fusion_type is not None:
        config["ABLATION_FUSION_TYPE"] = str(args.ablation_fusion_type)
    if bool(args.ablation_stat_stream):
        config["ABLATION_STAT_STREAM"] = True
    if bool(args.ablation_lab_center):
        config["ABLATION_LAB_CENTER"] = True
    if bool(args.ablation_lab_vec):
        config["ABLATION_LAB_VEC"] = True
    if args.lab_point_csv:
        config["LAB_POINT_CSV"] = str(Path(args.lab_point_csv))
    # 兜底：开了 lab_vec 但 config 里没有可用路径时，用默认查表文件
    if bool(args.ablation_lab_vec) and not config.get("LAB_POINT_CSV"):
        _def_lab = Path("/root/autodl-tmp/peggy/lab_point_by_name.csv")
        if _def_lab.is_file():
            config["LAB_POINT_CSV"] = str(_def_lab)
            logger.info(f"[lab_point] --lab-point-csv 未给出，自动使用 {_def_lab}")
    if bool(args.ablation_delta_lab):
        config["ABLATION_DELTA_LAB"] = True
        config["ABLATION_LAB_CENTER"] = True
    if args.lab_delta_channels:
        config["LAB_DELTA_CHANNELS"] = args.lab_delta_channels
    if args.lab_delta_scale:
        config["LAB_DELTA_SCALE"] = str(args.lab_delta_scale)
    if args.ablation_loss_type is not None:
        config["ABLATION_LOSS_TYPE"] = str(args.ablation_loss_type)
    if bool(args.multi_head):
        config["MULTI_HEAD"] = True
        # F13: 不传 --attributes 时从 ckpt 的 config 读，避免与训练侧头顺序/数量不一致。
        _ck_attrs = _read_ckpt_attributes(args.resume) if args.attributes is None else None
        if _ck_attrs:
            config["ATTRIBUTE_HEAD_NAMES"] = list(_ck_attrs)
            logger.info(f"[ckpt] ATTRIBUTE_HEAD_NAMES 取自 checkpoint：{_ck_attrs}")
        elif args.attributes is None or str(args.attributes).strip().lower() == "all":
            config["ATTRIBUTE_HEAD_NAMES"] = list(ALL_ATTRIBUTES)
        else:
            config["ATTRIBUTE_HEAD_NAMES"] = [s.strip() for s in str(args.attributes).split(",") if s.strip()]
    if args.model_backbone is not None:
        config["MODEL_BACKBONE"] = str(args.model_backbone)      # F13
    from predict_p.gt import resolve_gt
    resolve_gt(config, args.gt_excel, args.attribute_gt_dir, formal=args.formal)
    if args.no_pretrained:
        config["MODEL"]["face_stream"]["rgb_pretrained"] = False
        config["MODEL"]["global_stream"]["pretrained"] = False
    if args.batch_size:
        config["TRAINING"]["batch_size"] = int(args.batch_size)
    if "DATALOADER" not in config or not isinstance(config["DATALOADER"], dict):
        config["DATALOADER"] = {}
    if args.num_workers is not None:
        config["DATALOADER"]["num_workers"] = int(args.num_workers)
    if args.exp_name is not None:
        en = str(args.exp_name).strip()
        if en:
            config["OUTPUT_ROOT"] = str(Path(config["OUTPUT_ROOT"]) / en)

    _apply_model_variant_overrides(config)
    if args.race:
        _apply_race_overrides(config, args.race)
        if args.split_mode == "loso":
            if not args.fold_model:
                raise SystemExit("--split-mode loso 需要同时给 --fold-model（如 f05 / m09）")
            _apply_loso_overrides(config, args.race, args.fold_model, args.holdout_scene)
            logger.info(f"[loso] race={args.race} holdout={args.fold_model} val_scene={args.holdout_scene}")
        elif args.split_mode == "loso_strict":
            if not args.fold_model:
                raise SystemExit("--split-mode loso_strict 需要同时给 --fold-model（如 f05 / m09）")
            from predict_p.train import _apply_loso_strict_overrides
            _apply_loso_strict_overrides(config, args.race, args.fold_model, args.inner_fold)
            logger.info(f"[loso_strict] race={args.race} holdout={args.fold_model} "
                        f"inner_val={config.get('LOSO_INNER_FOLD')}")

    # Auto-detect checkpoint fusion type (e.g. ablation_concat has concat_mlp keys → needs ABLATION_FUSION_TYPE=concat)
    if args.ablation_fusion_type is None and args.resume:
        resume_path = Path(args.resume)
        if not resume_path.is_file():
            resume_path = resume_path / "best_model.pth"
        detected = _detect_ckpt_fusion_type(resume_path)
        if detected == "concat":
            config["ABLATION_FUSION_TYPE"] = "concat"
            logger.info(f"[auto-detect] Checkpoint used concat fusion → set ABLATION_FUSION_TYPE=concat")

    # Auto-detect face_only checkpoint (missing global_stream / fusion keys)
    if not config.get("ABLATION_FACE_ONLY", False) and args.resume:
        resume_path = Path(args.resume)
        if not resume_path.is_file():
            resume_path = resume_path / "best_model.pth"
        if _detect_ckpt_face_only(resume_path):
            config["ABLATION_FACE_ONLY"] = True
            logger.info(f"[auto-detect] Checkpoint is face_only (no global/fusion keys) → set ABLATION_FACE_ONLY=True")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s", force=True)

    configure(args, config, training=False)
    return config


def evaluate_config(args, config):
    trainer = Trainer(config)

    # 加载 per-attribute GT（multi-head 与单头都要用：7.3 起单头也按图名取真实 GT）
    per_attr_gt = None
    per_attr_lab = None
    if args.data_root or args.gt_excel or args.attribute_gt_dir or args.formal:
        gt_dir = Path(config["ATTRIBUTE_GT_DIR"])
        logger.info(f"Loading per-attribute GT from {gt_dir} ...")
        per_attr_gt, per_attr_lab = load_per_attribute_gt(str(gt_dir))
        logger.info(f"  Loaded GT for {len(ALL_ATTRIBUTES)} attributes × {len(per_attr_gt)} samples")

    # 推理
    logger.info(f"Running inference on {args.split} set...")
    result = run_test_with_metadata(trainer, ckpt_path=args.resume, split=args.split)

    # 打印 Overall (01Preference)
    ps = result["predictions"]
    pred0 = ps[:, 0] if (ps.ndim == 2 and ps.shape[1] > 1) else ps.flatten()
    metadata = result["metadata"]
    tgt0 = np.full(len(metadata), np.nan)
    if per_attr_gt:
        for i, meta in enumerate(metadata):
            tgt0[i] = per_attr_gt.get(meta["original_name"], {}).get("01Preference", np.nan)
    m0 = compute_metrics_for_column(pred0, tgt0)
    print("\n" + "=" * 50)
    print("  OVERALL (01Preference)")
    print("=" * 50)
    for k, v in m0.items():
        print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")

    if bool(args.multi_head):
        dead = set(getattr(trainer, "untrained_heads", []) or [])
        print("\n  Per-attribute Pearson r:")
        if dead:
            print(f"    [dead-head] 这些 head 在 train 中无有效标签，权重为随机初始化，指标记 N/A: {sorted(dead)}")
        for col_idx, attr in enumerate(ALL_ATTRIBUTES):
            if attr in dead:
                # F30: 该 head 从未获得梯度，其输出与标签无关，不得当成模型能力汇报
                print(f"    {attr}: pearson_r=N/A (untrained)")
                continue
            pc = ps[:, col_idx]
            tc = np.full(len(metadata), np.nan)
            if per_attr_gt:
                for i, meta in enumerate(metadata):
                    tc[i] = per_attr_gt.get(meta["original_name"], {}).get(attr, np.nan)
            am = compute_metrics_for_column(pc, tc)
            r_str = f"{am.get('pearson_r', float('nan')):.4f}" if np.isfinite(am.get('pearson_r', float('nan'))) else "N/A"
            print(f"    {attr}: pearson_r={r_str}")

    print("=" * 50)

    # 导出 xlsx
    exp_dir = Path(trainer.config["OUTPUT_DIR"])
    output_xlsx = exp_dir / "results" / f"test_results.xlsx"
    export_to_xlsx(str(output_xlsx), args, result, per_attr_gt, per_attr_lab,
                   untrained_heads=list(getattr(trainer, "untrained_heads", []) or []))

    if bool(getattr(args, "if_render", False)):
        config["MASK_ROOT"] = str(getattr(args, "mask_root", "/root/autodl-tmp/mask"))
        _render_pred_pics(config, args, result,
                          ALL_ATTRIBUTES if args.multi_head else ["01Preference"])


if __name__ == "__main__":
    main()
