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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred-dir", required=True, help="infer_cfd.py 输出目录（含 cfd_predictions.xlsx）")
    ap.add_argument("--norming", default="/root/autodl-tmp/cfd/CFD_norming_data.csv")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    pred_dir = Path(a.pred_dir)
    df_pred = load_predictions(pred_dir)
    df_norm = pd.read_csv(a.norming)
    df_norm["_target"] = df_norm["Target"].map(_norm_target)

    # P0 修正（审计 2026-12-21）：
    #  - 先只取「中性 -N」的预测（表情多的身份会让权重更大）
    #  - 一身份一条（去重）+ 与 norming 一对一合并
    if "图片名" in df_pred.columns:
        df_pred = df_pred[df_pred["图片名"].astype(str).str.endswith("-N")].copy()
    n_pred_before = len(df_pred)
    df_pred = df_pred.drop_duplicates(subset=["_target"], keep="first")
    df_norm = df_norm.drop_duplicates(subset=["_target"], keep="first")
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
        for c in cfd_cols:
            if c not in merged.columns:
                print(f"[skip] {attr} -> {c}: norming 里没有该列")
                continue
            r, n = _pearson(merged[pcol], merged[c])
            rho, _ = _spearman(merged[pcol], merged[c])
            rows.append({"attribute": attr, "cfd_column": c,
                         "pearson_r": round(r, 4), "spearman_rho": round(rho, 4), "n": n})
            print(f"  {attr:20s} -> {c:22s} r={r:.4f} rho={rho:.4f} n={n}")

    summary = pd.DataFrame(rows)
    out = Path(a.out) if a.out else pred_dir / "cfd_holdout_result.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        summary.to_excel(w, sheet_name="Summary", index=False)
        for nation, sub in merged.groupby("_nation", sort=True):
            rrows = []
            for attr, cfd_cols in ATTR_TO_CFD.items():
                pcol = f"score_{attr}"
                if pcol not in sub.columns:
                    continue
                for c in cfd_cols:
                    if c not in sub.columns:
                        continue
                    r, n = _pearson(sub[pcol], sub[c])
                    rho, _ = _spearman(sub[pcol], sub[c])
                    rrows.append({"attribute": attr, "cfd_column": c,
                                  "pearson_r": round(r, 4), "spearman_rho": round(rho, 4), "n": n})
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
