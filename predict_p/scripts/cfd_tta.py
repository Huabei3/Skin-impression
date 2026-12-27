"""2.3 域适应：TTA（Test-Time Adaptation，BN 统计量适配）在 CFD 上。

对应 todo_cross_dataset_generalization_20261223.md §2.3：
  - 用 CFD 的**无标签**样本（全部 -N 图，不看 norming 分数）在 `train()` 模式下过一遍模型
    → 更新 BatchNorm 的 running_mean / running_var（只动 BN 统计量，不动权重）
  - 再 `eval()` 做预测 → 与「不做 TTA」对比
  - 报 Pearson r / Spearman ρ / Kendall τ / 线性重标定 RMSE

为什么可行：CFD 与 deepskin 的肤色/光照分布差异会让 BN 的 running stats 失配
（典型 domain shift）。用目标域无标签数据重估 BN 统计量（TENT/EATA 的最简形式）
是最轻的域适应，**不训练、不引入新参数**。

用法
----
python predict_p/scripts/cfd_tta.py \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD \
  --norming /root/autodl-tmp/cfd/CFD_norming_data.csv \
  --race-ckpt AS --cfd-nations AF,AM \
  --resume .../ICME_ablation_full_v3_loss_mask/predict_p_AS/checkpoints/best_model.pth \
  --out .../cfd_tta.xlsx

输出
----
xlsx `TTA` sheet：attribute | cfd_column | n | r_noTTA | r_TTA | rho_noTTA | rho_TTA | tau_noTTA | tau_TTA
"""
from __future__ import annotations

import argparse
import copy as _copy
import re
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torchvision.transforms as T
from PIL import Image
from torch.utils.data import DataLoader

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import predict_p.models.network as N  # noqa: E402
from predict_p.config import Config  # noqa: E402
from predict_p.infer_cfd import CFD_TO_DSKIN, CFDDataset, collate_drop_none, collect_samples  # noqa: E402

ATTR_TO_CFD = {
    "02Attractiveness": ["Attractive_mean"],
    "03Feminine": ["Feminine_mean"],
    "05Youth": ["Babyfaced_mean"],
    "04Cooperative": ["Trustworthy_mean"],
}


def _norm_target(s: str) -> str:
    m = re.search(r"([A-Z]{2}-\d{3})", str(s))
    return m.group(1) if m else str(s)


def _pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y); x, y = x[m], y[m]
    if len(x) < 3 or x.std() == 0 or y.std() == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def _spearman(x, y):
    try:
        from scipy.stats import spearmanr
        return float(spearmanr(x, y).correlation)
    except Exception:  # noqa: BLE001
        return float("nan")


def _kendall(x, y):
    try:
        from scipy.stats import kendalltau
        return float(kendalltau(x, y).statistic)
    except Exception:  # noqa: BLE001
        return float("nan")


def _lin_rmse(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y); x, y = x[m], y[m]
    if len(x) < 3:
        return float("nan")
    a, b = np.polyfit(x, y, 1)
    return float(np.sqrt(np.mean((a * x + b - y) ** 2)))


def _load_model(ckpt: Path, device, race_ckpt: str = "AS"):
    state = torch.load(str(ckpt), map_location="cpu")
    sd = state.get("model_state_dict", state)
    ck_cfg = state.get("config", {}) or {}
    cfg = _copy.deepcopy(Config.get_config_dict())
    cfg.update(_copy.deepcopy(ck_cfg))
    cfg["MULTI_HEAD"] = True
    cfg.setdefault("MODEL", {}).setdefault("face_stream", {})["rgb_pretrained"] = False
    cfg["MODEL"].setdefault("global_stream", {})["pretrained"] = False
    ck_name = str(ck_cfg.get("MODEL_NAME", "") or "")
    if ck_name and not ck_name.endswith(f"_{race_ckpt}"):
        raise SystemExit(f"MODEL_NAME={ck_name} 与 --race-ckpt={race_ckpt} 不一致")
    for k, tag in (("ABLATION_STAT_STREAM", "stat_stream"),
                   ("PRIOR_SKIN_MASK_POOL", "B2"),
                   ("PRIOR_ILLUMINANT_FILM", "B3")):
        if bool(cfg.get(k, False)):
            raise SystemExit(f"该 ckpt 启用了 {tag}，CFD 无同定义条件 → 拒绝")
    if str(cfg.get("PRIOR_COLOR_ADAPTER", "none")).lower() != "none" or bool(cfg.get("PRIOR_COLOR_RESIDUAL", False)):
        raise SystemExit("该 ckpt 启用了 B1，CFD 无 phase1 条件 → 拒绝")
    try:
        from predict_p.test_only import _apply_model_variant_overrides
        _apply_model_variant_overrides(cfg)
    except Exception:  # noqa: BLE001
        pass
    model = N.create_model(cfg, model_variant=str(cfg.get("MODEL_VARIANT", "v3"))).to(device)
    model.load_state_dict(sd, strict=True)
    model.eval()
    return model, cfg


@torch.no_grad()
def _predict(model, loader, device):
    outs = []
    for packed in loader:
        if packed is None:
            continue
        faces, globs, lps, idxs = packed
        out = model(faces.to(device), None, globs.to(device), stat_features=None,
                    lab_point=lps.to(device))
        scores = out[0] if isinstance(out, tuple) else out
        outs.append((torch.sigmoid(scores).float().cpu().numpy(), idxs.numpy()))
    probs = np.concatenate([o[0] for o in outs]); idx = np.concatenate([o[1] for o in outs])
    return probs, idx


@torch.no_grad()
def _bn_adapt(model, loader, device, momentum=0.1):
    """只用无标签数据更新 BN 的 running stats（不训练参数）。

    P1 修正（审计 2026-12-27）：
      - 不再整体 model.train()（会连带打开 Dropout → 适配时随机性 + 末批单样本报错）；
        改为**整体 eval**，只把 BN 层临时设为 train 并显式覆盖 momentum。
      - 返回「各 BN 层的 running_mean 平均移动量」（取平均，不是求和）。
      - 小批处理：batch_size == 1 的末批跳过（BatchNorm 需要 >1 样本）。
    """
    bns_before = {n: m.running_mean.clone()
                  for n, m in model.named_modules()
                  if isinstance(m, torch.nn.modules.batchnorm._BatchNorm) and m.running_mean is not None}
    bn_modules = [m for m in model.modules() if isinstance(m, torch.nn.modules.batchnorm._BatchNorm)]
    orig_mom = [getattr(m, "momentum", momentum) for m in bn_modules]

    model.eval()
    for m in bn_modules:
        m.train()
        m.momentum = momentum
    try:
        for packed in loader:
            if packed is None:
                continue
            faces, globs, lps, _ = packed
            if faces.shape[0] < 2:
                continue            # 单样本末批：BN 的 batch 统计无意义，跳过
            model(faces.to(device), None, globs.to(device), stat_features=None, lab_point=lps.to(device))
    finally:
        for m, mm in zip(bn_modules, orig_mom):
            m.momentum = mm
            m.eval()
    # 报告：各 BN 层 running_mean 的「平均」移动量
    diffs = []
    for n, m in model.named_modules():
        if isinstance(m, torch.nn.modules.batchnorm._BatchNorm) and n in bns_before and m.running_mean is not None:
            diffs.append(float((m.running_mean - bns_before[n]).abs().mean()))
    return float(np.mean(diffs)) if diffs else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfd-root", default="/root/autodl-tmp/cfd/Images/CFD")
    ap.add_argument("--norming", default="/root/autodl-tmp/cfd/CFD_norming_data.csv")
    ap.add_argument("--race-ckpt", default="AS")
    ap.add_argument("--cfd-nations", default=None)
    ap.add_argument("--resume", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--num-workers", type=int, default=2)
    a = ap.parse_args()

    torch.manual_seed(0); np.random.seed(0)

    cfd_nations = {s.strip().upper() for s in a.cfd_nations.split(",")} if a.cfd_nations else None
    from predict_p.infer_cfd import default_nations_for_race
    cfd_nations = default_nations_for_race(a.race_ckpt, cfd_nations)

    ckpt = Path(a.resume)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, cfg = _load_model(ckpt, device, race_ckpt=a.race_ckpt)
    print("[ckpt] strict=OK")

    samples = collect_samples(Path(a.cfd_root), cfd_nations, None)
    samples = [s for s in samples if s[3] is not None and s[4] is not None]
    samples = [s for s in samples if str(s[2]).endswith("-N")]
    print(f"[data] {len(samples)} 张 -N")

    from predict_p.data.dataset import _resize_keep_aspect
    _sz = tuple(cfg.get("FACE_INPUT_SIZE", (224, 224)))
    _rm = str(cfg.get("IMAGE_RESIZE_MODE", "pad")).lower().strip()
    if _rm == "pad":
        tf = T.Compose([T.Lambda(lambda im: _resize_keep_aspect(im, _sz)), T.ToTensor(),
                        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])
    else:
        tf = T.Compose([T.Resize(_sz), T.ToTensor(),
                        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])
    ds = CFDDataset(samples, tf, "face-mean")
    loader = DataLoader(ds, batch_size=a.batch_size, shuffle=False,
                        num_workers=a.num_workers, pin_memory=True,
                        collate_fn=collate_drop_none)

    # 1) 不做 TTA 的预测（eval + 原 BN stats）
    probs_no, idx_no = _predict(model, loader, device)
    _o1 = np.argsort(idx_no); probs_no = probs_no[_o1]; idx_no = idx_no[_o1]
    # 2) 做 TTA：用无标签数据更新 BN stats，再预测
    moved = _bn_adapt(model, loader, device)
    print(f"[tta] BN running stats 平均移动 {moved:.4f}")
    probs_tta, idx_tta = _predict(model, loader, device)
    _o2 = np.argsort(idx_tta); probs_tta = probs_tta[_o2]; idx_tta = idx_tta[_o2]
    if not np.array_equal(idx_no, idx_tta):
        raise SystemExit("TTA 前后 idx 不一致（丢图/顺序）")

    n_attr_cols = probs_no.shape[1]
    if len(attr_idx) != n_attr_cols:
        raise SystemExit(f"model.attribute_names ({len(attr_idx)}) != 预测列数 {n_attr_cols}")
    df_norm = pd.read_csv(a.norming)
    df_norm["_target"] = df_norm["Target"].map(_norm_target)
    df_norm = df_norm.drop_duplicates("_target", keep="first")
    tkeys = [_norm_target(samples[i][2]) for i in idx_no]

    # P0 修正（审计 2026-12-27）：列序必须来自 model.attribute_names（保存的属性顺序），
    # 不能用 ATTR_TO_CFD 字典顺序索引十头张量（02/03/05/04 ≠ 01/02/03/04/05）。
    attr_idx = {name: i for i, name in enumerate(getattr(model, "attribute_names", [])
                                                 or cfg.get("ATTRIBUTE_HEAD_NAMES", []))}
    rows = []
    for attr, cols in ATTR_TO_CFD.items():
        if attr not in attr_idx:
            print(f"[skip] {attr}: 不在 model.attribute_names 里")
            continue
        j = attr_idx[attr]
        for c in cols:
            if c not in df_norm.columns:
                continue
            y = df_norm.set_index("_target").reindex(tkeys)[c].to_numpy()
            ok = np.isfinite(y)
            if ok.sum() < 10:
                continue
            p_no = probs_no[ok, j]; p_tta = probs_tta[ok, j]
            rows.append({
                "attribute": attr, "cfd_column": c, "n": int(ok.sum()),
                "r_noTTA": round(_pearson(p_no, y[ok]), 4),
                "r_TTA": round(_pearson(p_tta, y[ok]), 4),
                "rho_noTTA": round(_spearman(p_no, y[ok]), 4),
                "rho_TTA": round(_spearman(p_tta, y[ok]), 4),
                "tau_noTTA": round(_kendall(p_no, y[ok]), 4),
                "tau_TTA": round(_kendall(p_tta, y[ok]), 4),
                "linRMSE_noTTA": round(_lin_rmse(p_no, y[ok]), 4),
                "linRMSE_TTA": round(_lin_rmse(p_tta, y[ok]), 4),
            })
            print(f"  {attr:20s} -> {c:22s} r: {rows[-1]['r_noTTA']:.4f} -> {rows[-1]['r_TTA']:.4f}  n={ok.sum()}")

    out = Path(a.out) if a.out else ckpt.parent.parent / "results" / "cfd_tta.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        pd.DataFrame(rows).to_excel(w, sheet_name="TTA", index=False)
    print(f"[out] {out}")


if __name__ == "__main__":
    main()
