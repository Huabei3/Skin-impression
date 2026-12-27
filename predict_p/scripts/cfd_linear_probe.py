"""2.2 少样本适配：CFD 上的 linear probe（冻结 backbone，只训线性头）。

对应 todo_cross_dataset_generalization_20261223.md §2.2：
  - 冻结 backbone（face_stream / global_stream / fusion 全部不更新）
  - 取融合后的 `fused` 特征（256 维，来自 `network.forward` 的 fusion 输出）
  - 在 CFD 上训练**线性头**（Linear 256 → 1），目标 = CFD norming 的列
  - 评估：Pearson r / Spearman ρ / Kendall τ / 线性重标定 RMSE

用法
----
python predict_p/scripts/cfd_linear_probe.py \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD \
  --norming /root/autodl-tmp/cfd/CFD_norming_data.csv \
  --race-ckpt AS --cfd-nations AF,AM \
  --resume .../ICME_ablation_full_v3_loss_mask/predict_p_AS/checkpoints/best_model.pth \
  --out /root/autodl-tmp/deepskin_module/predict_p/output_cfd/ICME_ablation_full_v3_loss_mask/predict_p_AS/cfd_linear_probe.xlsx

逻辑
----
1. 用 infer_cfd 的同一套模型/配置恢复 + strict 加载（复用 infer_cfd 的 main 逻辑太耦合，
   这里自己写轻量版：deepcopy ck_cfg、禁用预训练、strict=True、核对 MODEL_NAME）。
2. 冻结所有参数（requires_grad=False）；用 forward hook 抓 `fused`。
3. 对每个可映射的 (deepskin 属性, CFD 列)：用「全部 CFD -N 样本」的 fused 特征，
   做 5-fold CV（或 80/20）训练线性头 `Linear(256→1)`，报 out-of-fold 的
   r / rho / tau / lin_rescale_rmse。

⚠️ 这只用 CFD 的 norming 列（弱标签），是「少样本适配能救多少」的探索，
   不是「在 CFD 上训了模型就能推广到 CFD」——写论文时要说清这是「linear probe
   的诊断，不是新的 SOTA 声明」。
"""
from __future__ import annotations

import argparse
import copy as _copy
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torchvision.transforms as T
from PIL import Image
from torch.utils.data import DataLoader, Dataset

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import predict_p.models.network as N  # noqa: E402
from predict_p.config import Config  # noqa: E402
from predict_p.infer_cfd import CFD_TO_DSKIN, CFDDataset, collate_drop_none, collect_samples  # noqa: E402

# 可映射的 (deepskin 属性 -> CFD 列) —— 与 cfd_holdout.py 一致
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
    ap.add_argument("--epochs", type=int, default=200)
    ap.add_argument("--lr", type=float, default=1e-2)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--mode", choices=["linear", "fewshot"], default="linear",
                    help="linear=全数据 5-fold OOF 线性头；fewshot=每折仅用 n-shot 训练样本")
    ap.add_argument("--nshot", type=int, default=10,
                    help="fewshot 模式每折的训练样本数（TODO 建议 10 / 100）")
    a = ap.parse_args()

    torch.manual_seed(a.seed); np.random.seed(a.seed)

    cfd_nations = {s.strip().upper() for s in a.cfd_nations.split(",")} if a.cfd_nations else None
    # P0 修正（审计 2026-12-27）：与 infer_cfd 主入口一致 —— 省略时按 race 自动选（排除 LF/LM）
    from predict_p.infer_cfd import default_nations_for_race
    cfd_nations = default_nations_for_race(a.race_ckpt, cfd_nations)

    ckpt = Path(a.resume)
    state = torch.load(str(ckpt), map_location="cpu")
    sd = state.get("model_state_dict", state)
    ck_cfg = state.get("config", {}) or {}

    cfg = _copy.deepcopy(Config.get_config_dict())
    cfg.update(_copy.deepcopy(ck_cfg))
    cfg["MULTI_HEAD"] = True
    cfg.setdefault("MODEL", {}).setdefault("face_stream", {})["rgb_pretrained"] = False
    cfg["MODEL"].setdefault("global_stream", {})["pretrained"] = False
    # P0 修正（审计 2026-12-27）：核对 MODEL_NAME 与 race；拒绝缺条件的 B1/B2/B3/stat_stream
    ck_name = str(ck_cfg.get("MODEL_NAME", "") or "")
    if ck_name and not ck_name.endswith(f"_{a.race_ckpt}"):
        raise SystemExit(f"MODEL_NAME={ck_name} 与 --race-ckpt={a.race_ckpt} 不一致")
    for k, tag in (("ABLATION_STAT_STREAM", "stat_stream"),
                   ("PRIOR_SKIN_MASK_POOL", "B2 skin-mask"),
                   ("PRIOR_ILLUMINANT_FILM", "B3 illum-film")):
        if bool(cfg.get(k, False)):
            raise SystemExit(f"该 ckpt 启用了 {tag}，CFD 无同定义条件 → 拒绝")
    if str(cfg.get("PRIOR_COLOR_ADAPTER", "none")).lower() != "none" or bool(cfg.get("PRIOR_COLOR_RESIDUAL", False)):
        raise SystemExit("该 ckpt 启用了 B1（color adapter / residual），CFD 无 phase1 条件 → 拒绝")
    _apply = getattr(__import__("predict_p.test_only", fromlist=["_apply_model_variant_overrides"]),
                     "_apply_model_variant_overrides", None)
    if _apply:
        _apply(cfg)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = N.create_model(cfg, model_variant=str(cfg.get("MODEL_VARIANT", "v3"))).to(device)
    model.load_state_dict(sd, strict=True)
    model.eval()
    for p in model.parameters():
        p.requires_grad = False
    print(f"[ckpt] strict=OK  {ckpt.parent.parent.name}")

    # 抓 fused：对 fusion 模块挂 forward hook（forward 里 fused = self.fusion(...)）
    feats = {}

    def _hook(_m, _inp, out):
        feats["fused"] = out.detach()

    if bool(cfg.get("ABLATION_FACE_ONLY", False)):
        raise SystemExit("该 ckpt 是 face_only（无 fusion 路径）→ hook 抓不到 fused，拒绝")
    h = model.fusion.register_forward_hook(_hook)

    samples = collect_samples(Path(a.cfd_root), cfd_nations, None)
    samples = [s for s in samples if s[3] is not None and s[4] is not None]
    samples = [s for s in samples if str(s[2]).endswith("-N")]
    print(f"[data] {len(samples)} 张 -N  mode={a.mode} nshot={a.nshot}")

    # P0 修正（审计 2026-12-27）：预处理与训练一致 = pad（等比缩放+补边），不是 T.Resize 拉伸
    from predict_p.data.dataset import _resize_keep_aspect
    _sz = tuple(cfg.get("FACE_INPUT_SIZE", (224, 224)))
    _resize_mode = str(cfg.get("IMAGE_RESIZE_MODE", "pad")).lower().strip()
    if _resize_mode == "pad":
        tf = T.Compose([T.Lambda(lambda im: _resize_keep_aspect(im, _sz)), T.ToTensor(),
                        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])
    else:
        tf = T.Compose([T.Resize(_sz), T.ToTensor(),
                        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])
    loader = DataLoader(CFDDataset(samples, tf, "face-mean"), batch_size=a.batch_size,
                        shuffle=False, num_workers=a.num_workers, pin_memory=True,
                        collate_fn=collate_drop_none)

    all_feats, all_idx = [], []
    with torch.no_grad():
        for packed in loader:
            if packed is None:
                continue
            faces, globs, lps, idxs = packed
            model(faces.to(device), None, globs.to(device), stat_features=None,
                  lab_point=lps.to(device))
            all_feats.append(feats["fused"].cpu().numpy())
            all_idx.append(idxs.numpy())
    h.remove()
    X = np.concatenate(all_feats); idx = np.concatenate(all_idx)
    # P0 修正（审计 2026-12-27）：按 idx 回取身份（不假定样本顺序 == batch 顺序）
    _order = np.argsort(idx)
    X = X[_order]; idx = idx[_order]
    print(f"[feat] X={X.shape}")

    # 目标：CFD norming
    df_norm = pd.read_csv(a.norming)
    df_norm["_target"] = df_norm["Target"].map(_norm_target)
    if df_norm["_target"].duplicated().any():
        raise SystemExit("norming 有重复 Target，中止（不静默 keep-first）")
    # P0 修正：按 idx 回取身份（samples[idx]），而不是假定 samples 顺序
    tkeys = [_norm_target(samples[i][2]) for i in idx]

    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    Xt = torch.tensor(X, dtype=torch.float32)
    rows = []
    for attr, cols in ATTR_TO_CFD.items():
        for c in cols:
            if c not in df_norm.columns:
                continue
            y = df_norm.set_index("_target").reindex(tkeys)[c].to_numpy()
            ok = np.isfinite(y)
            if ok.sum() < 10:
                continue
            Xi = Xt[ok]; yi = torch.tensor(y[ok], dtype=torch.float32)
            # 5-fold CV 的 out-of-fold 预测
            fold = np.arange(len(yi)) % a.folds
            oof = np.zeros(len(yi))
            for k in range(a.folds):
                tr = fold != k; te = fold == k
                if a.mode == "fewshot":
                    # 2.2 few-shot：只用 n-shot 训练样本（按固定 seed 抽）
                    tr_idx = np.where(tr)[0]
                    if a.nshot > len(tr_idx):
                        raise SystemExit(
                            f"nshot={a.nshot} 超过训练池 {len(tr_idx)}（fold {k}）→ 不能静默缩小；"
                            f"请改小 --nshot")
                    rng = np.random.RandomState(a.seed + k)
                    sel = rng.choice(tr_idx, size=a.nshot, replace=False)
                    tr_sel = np.zeros(len(yi), dtype=bool); tr_sel[sel] = True
                    tr = tr_sel
                head = nn.Linear(Xi.shape[1], 1).to(dev)
                opt = torch.optim.Adam(head.parameters(), lr=a.lr)
                Xtr, ytr = Xi[tr].to(dev), yi[tr].to(dev)
                mu, sd_ = Xtr.mean(0), Xtr.std(0).clamp_min(1e-6)
                Xtr_n = (Xtr - mu) / sd_
                for _ in range(a.epochs):
                    opt.zero_grad()
                    loss = ((head(Xtr_n).squeeze(1) - ytr) ** 2).mean()
                    loss.backward(); opt.step()
                with torch.no_grad():
                    pred = head(((Xi[te].to(dev) - mu) / sd_)).squeeze(1).cpu().numpy()
                oof[te] = pred
            r = _pearson(oof, y[ok]); rho = _spearman(oof, y[ok]); tau = _kendall(oof, y[ok])
            lin = _lin_rmse(oof, y[ok])
            rows.append({"attribute": attr, "cfd_column": c, "n": int(ok.sum()),
                         "pearson_r": round(r, 4), "spearman_rho": round(rho, 4),
                         "kendall_tau": round(tau, 4), "lin_rescale_rmse": round(lin, 4)})
            print(f"  {attr:20s} -> {c:22s} r={r:.4f} rho={rho:.4f} tau={tau:.4f} linRMSE={lin:.4f} n={ok.sum()}")

    if a.out:
        out = Path(a.out)
    else:
        tag = "linear" if a.mode == "linear" else f"fewshot{a.nshot}"
        out = ckpt.parent.parent / "results" / f"cfd_linear_probe_{tag}_seed{a.seed}.xlsx"
    sheet = "LinearProbe" if a.mode == "linear" else f"FewShot_{a.nshot}"
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        pd.DataFrame(rows).to_excel(w, sheet_name=sheet, index=False)
    print(f"[out] {out}")


if __name__ == "__main__":
    main()
