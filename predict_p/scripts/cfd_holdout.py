"""CFD held-out test：把模型在 CFD 上的预测与 CFD norming 评分做跨数据集相关。

输入
----
- `--pred-dir`  : infer_cfd.py 的输出目录（含 `cfd_predictions.xlsx`）
- `--norming`   : `CFD_norming_data.csv`（597 行 × 122 列）
- `--out`       : 汇总 xlsx（默认 `<pred-dir>/cfd_holdout_result.xlsx`）

CFD norming 里可映射到 deepskin 10 属性的列（按字符相近/语义）：

| deepskin 属性 | CFD norming | 强度 |
|---|---|---|
| 02Attractiveness | Attractive_mean | 直接（都是"吸引力"） |
| 03Feminine | Feminine_mean | 直接 |
| 05Youth | Babyfaced_mean | 近似（"娃娃脸"≈年轻） |
| 04Cooperative | Warm_mean / Trustworthy_mean | 近似 |
| 06Healthy | （CFD 无 health 列） | 跳过 |

因为 CFD 的评分是"对脸的客观印象"，不是"肤色偏好"（Preference），
所以 CFD 只能做**弱验证**（见 CFD_数据集说明.md §3）：
  - 路子 A 跨数据集相关（本脚本）
  - 路子 B 分布合理性（本脚本会附带输出 pred 的 min/mean/max）
  - 路子 C 仅推理展示（不报 r）

输出
----
- 控制台打印每个 (属性 × 映射列) 的 Pearson r / Spearman rho / n
- `--out` xlsx：
  - `Summary`：attribute | cfd_column | pearson_r | spearman_rho | p | n
  - `PerNation_{n}`：按 CFD 族裔（AF/AM/...）分组的 r

用法
----
python predict_p/scripts/cfd_holdout.py \
  --pred-dir /root/autodl-tmp/deepskin_module/predict_p/output_cfd/ICME_ablation_full_v3_loss_mask \
  --norming /root/autodl-tmp/cfd/CFD_norming_data.csv \
  --out /root/autodl-tmp/deepskin_module/predict_p/output_cfd/ICME_ablation_full_v3_loss_mask/cfd_holdout_result.xlsx
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd


# deepskin 属性 → CFD norming 列（可多列，全部算）
ATTR_TO_CFD = {
    "02Attractiveness": ["Attractive_mean"],
    "03Feminine": ["Feminine_mean"],
    "05Youth": ["Babyfaced_mean"],
    # Warm_mean 在 CFD_norming_data.csv 里整列为空（n=0）→ 只留 Trustworthy_mean
    "04Cooperative": ["Trustworthy_mean"],
}

# CFD norming 列 → deepskin 属性（反查）
CFD_TO_ATTR = {c: a for a, cols in ATTR_TO_CFD.items() for c in cols}


def _norm_target(s: str) -> str:
    """CFD 的 Target 形如 'AF-200'；图片名 stem 形如 'CFD-AF-200-228-N'。
    要把两边映射到同一个 key：'AF-200'。"""
    s = str(s).strip()
    m = re.search(r"([A-Z]{2}-\d{3})", s)
    if m:
        return m.group(1)
    # fallback: 取前两段
    parts = s.split("-")
    if len(parts) >= 2:
        return "-".join(parts[:2])
    return s


def _pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 3 or x.std() == 0 or y.std() == 0:
        return float("nan"), n
    r = float(np.corrcoef(x, y)[0, 1])
    return r, n


def _spearman(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 3:
        return float("nan"), n
    try:
        from scipy.stats import spearmanr
        r = float(spearmanr(x, y).correlation)
    except Exception:  # noqa: BLE001
        rx = pd.Series(x).rank().to_numpy()
        ry = pd.Series(y).rank().to_numpy()
        r = float(np.corrcoef(rx, ry)[0, 1])
    return r, n


def _kendall(x, y):
    """Kendall tau-b（秩相关，2.1 指标）。"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 3:
        return float("nan"), n
    try:
        from scipy.stats import kendalltau
        r = float(kendalltau(x, y).statistic)
    except Exception:  # noqa: BLE001
        r = float("nan")
    return r, n


def _lin_rescale_rmse(x, y):
    """2.1 线性重标定：在目标数据集上拟合 y' = a·x + b（只解释尺度，不算作弊），
    再报 RMSE。返回 (a, b, rmse)。"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    if len(x) < 3:
        return float("nan"), float("nan"), float("nan")
    a, b = np.polyfit(x, y, 1)
    pred = a * x + b
    rmse = float(np.sqrt(np.mean((pred - y) ** 2)))
    return float(a), float(b), rmse


def load_predictions(pred_dir: Path) -> pd.DataFrame:
    """读 infer_cfd.py 输出的 cfd_predictions.xlsx（每个 cfd_nation 一个 sheet）。
    合并成一个 DataFrame，并解析出 target key。"""
    f = pred_dir / "cfd_predictions.xlsx"
    if not f.is_file():
        alt = sorted(pred_dir.glob("cfd_predictions*.xlsx"))
        if not alt:
            raise FileNotFoundError(f"找不到 cfd_predictions.xlsx: {pred_dir}")
        f = alt[0]
    xl = pd.ExcelFile(f)
    frames = []
    for sh in xl.sheet_names:
        df = pd.read_excel(xl, sheet_name=sh)
        if "图片名" not in df.columns:
            continue
        df = df.copy()
        df["_target"] = df["图片名"].map(_norm_target)
        df["_nation"] = sh
        frames.append(df)
    if not frames:
        raise ValueError(f"cfd_predictions.xlsx 里没有可用 sheet: {xl.sheet_names}")
    return pd.concat(frames, ignore_index=True)


def _load_untrained(pred_dir: Path) -> set:
    """从 infer_cfd 输出目录的 upper/dir 或 ckpt 同级的 best_metrics.json 读 untrained_heads。"""
    import json
    # pred_dir 形如 .../ICME_ablation_xxx/predict_p_AS ；best_metrics.json 在 ckpt 的 results 下，
    # 但这里给的是 output 根下的（infer_cfd 的 out_dir），所以再找 find
    hits = list(pred_dir.glob("best_metrics.json")) + list(pred_dir.glob("results/best_metrics.json"))
    for h in hits:
        try:
            d = json.loads(h.read_text(encoding="utf-8"))
            return set(d.get("untrained_heads", []))
        except Exception:  # noqa: BLE001
            pass
    return set()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred-dir", required=True, help="infer_cfd.py 输出目录（含 cfd_predictions.xlsx）")
    ap.add_argument("--norming", default="/root/autodl-tmp/cfd/CFD_norming_data.csv")
    ap.add_argument("--untrained", default=None, help="逗号分隔未训练头（默认自动从 best_metrics.json 读）")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    pred_dir = Path(a.pred_dir)
    df_pred = load_predictions(pred_dir)
    df_norm = pd.read_csv(a.norming)
    df_norm["_target"] = df_norm["Target"].map(_norm_target)

    # 未训练头（审计 2026-12-21 再审）：CA=02/04；AF/SA=02/04/09/10；AS 无
    untrained = set(a.untrained.split(",")) if a.untrained else _load_untrained(pred_dir)
    if not untrained:
        # 从同辈 predict_p_*/ 的 best_metrics 推断（按 _nation → race 选）
        nats = set(df_pred["_nation"].unique()) if "_nation" in df_pred.columns else set()
        race = None
        for n in nats:
            if n in ("AF","AM"): race = "AS"
            elif n in ("BF","BM"): race = "AF"
            elif n in ("LF","LM"): race = "SA"
            elif n in ("WF","WM"): race = "CA"
        if race:
            sib = pred_dir.parent / f"predict_p_{race}" / "results" / "best_metrics.json"
            if sib.is_file():
                try:
                    import json as _j
                    untrained = set(_j.loads(sib.read_text(encoding="utf-8")).get("untrained_heads", []))
                except Exception:  # noqa: BLE001
                    untrained = set()
    if untrained:
        print(f"[untrained] 排除 {len(untrained)} 个未训练头（不进相关性）: {sorted(untrained)}")

    # P0 修正（审计 2026-12-21）：
    #  - 先只取「中性 -N」的预测（表情多的身份会让权重更大）
    #  - 一身份一条：重复必须先**报告**，不能静默 keep-first（再审意见）
    if "图片名" in df_pred.columns:
        df_pred = df_pred[df_pred["图片名"].astype(str).str.endswith("-N")].copy()
    n_pred_before = len(df_pred)
    dup = int(df_pred["_target"].duplicated().sum())
    if dup:
        dups = df_pred.loc[df_pred["_target"].duplicated(keep=False), ["_target", "图片名"]].drop_duplicates()
        print(f"[dup] 存在 {dup} 条重复 Target（同身份多条 -N 预测），列前 10:"); print(dups.head(10).to_string(index=False))
        raise SystemExit("存在重复身份预测，请先核查（不静默丢弃）。")
    df_pred = df_pred.drop_duplicates(subset=["_target"], keep="first")
    dupn = int(df_norm["_target"].duplicated().sum())
    if dupn:
        print(f"[dup] norming 有 {dupn} 条重复 Target，列前 10:"); print(df_norm.loc[df_norm["_target"].duplicated(keep=False), "_target"].head(10).to_string(index=False))
        raise SystemExit("norming 存在重复 Target，请先核查。")
    n_nations = df_pred["_nation"].nunique() if "_nation" in df_pred.columns else 0

    merged = df_pred.merge(df_norm[["_target"] + [c for c in df_norm.columns if c.endswith("_mean")]],
                           on="_target", how="left", validate="one_to_one")
    print(f"[data] pred(-N)={len(df_pred)}/{n_pred_before} unique_targets={len(df_pred)} "
          f"norming={len(df_norm)} merged={len(merged)} "
          f"matched={int(merged['Attractive_mean'].notna().sum())}")

    rows = []
    for attr, cfd_cols in ATTR_TO_CFD.items():
        pcol = f"score_{attr}"
        if pcol not in merged.columns:
            print(f"[skip] {attr}: 预测里没有 {pcol}")
            continue
        if attr in untrained:
            print(f"[skip] {attr}: 未训练头（untrained_heads），不进相关性")
            continue
        for c in cfd_cols:
            if c not in merged.columns:
                print(f"[skip] {attr} -> {c}: norming 里没有该列")
                continue
            r, n = _pearson(merged[pcol], merged[c])
            rho, _ = _spearman(merged[pcol], merged[c])
            tau, _ = _kendall(merged[pcol], merged[c])
            a_ls, b_ls, rmse_ls = _lin_rescale_rmse(merged[pcol], merged[c])
            rows.append({"attribute": attr, "cfd_column": c,
                         "pearson_r": round(r, 4), "spearman_rho": round(rho, 4),
                         "kendall_tau": round(tau, 4),
                         "lin_a": round(a_ls, 4), "lin_b": round(b_ls, 4),
                         "lin_rescale_rmse": round(rmse_ls, 4), "n": n})
            print(f"  {attr:20s} -> {c:22s} r={r:.4f} rho={rho:.4f} tau={tau:.4f} "
                  f"linRMSE={rmse_ls:.4f} n={n}")

    summary = pd.DataFrame(rows)
    out = Path(a.out) if a.out else pred_dir / "cfd_holdout_result.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="Summary", index=False)
        for nation, sub in merged.groupby("_nation", sort=True):
            rrows = []
            for attr, cfd_cols in ATTR_TO_CFD.items():
                pcol = f"score_{attr}"
                if pcol not in sub.columns or attr in untrained:
                    continue
                for c in cfd_cols:
                    if c not in sub.columns:
                        continue
                    r, n = _pearson(sub[pcol], sub[c])
                    rho, _ = _spearman(sub[pcol], sub[c])
                    tau, _ = _kendall(sub[pcol], sub[c])
                    a_ls, b_ls, rmse_ls = _lin_rescale_rmse(sub[pcol], sub[c])
                    rrows.append({"attribute": attr, "cfd_column": c,
                                  "pearson_r": round(r, 4), "spearman_rho": round(rho, 4),
                                  "kendall_tau": round(tau, 4),
                                  "lin_a": round(a_ls, 4), "lin_b": round(b_ls, 4),
                                  "lin_rescale_rmse": round(rmse_ls, 4), "n": n})
            pd.DataFrame(rrows).to_excel(w, sheet_name=f"PerNation_{nation}"[:31], index=False)
        # 分布合理性（路子 B）
        dist = []
        for attr in ATTR_TO_CFD:
            pcol = f"score_{attr}"
            if pcol in merged.columns:
                s = merged[pcol].astype(float)
                dist.append({"attribute": attr, "min": s.min(), "mean": s.mean(),
                             "max": s.max(), "std": s.std()})
        pd.DataFrame(dist).to_excel(w, sheet_name="PredDist", index=False)
    print(f"[out] {out}")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
