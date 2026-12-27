"""2.1 对照：自建 test 集的同口径指标（Pearson / Spearman / Kendall τ / 线性重标定 RMSE）。

背景：todo_cross_dataset_generalization_20261223.md §2.1 要求「同一个 checkpoint 在自建
test 集上的同指标 → 看掉多少」。自建 `test_metrics.json` 只含 pearson/spearman/rmse，
缺 Kendall τ 与线性重标定 RMSE；本脚本从 `test_results.xlsx` 的 `RawData_{attr}` 重算。

输入
----
- `--xlsx` : `test_results.xlsx`（test_only.py §15.4 导出；含 `RawData_{attr}` sheet）
- `--out`  : 汇总 xlsx（默认同目录 `self_test_metrics_{attr}.xlsx`）

`RawData_{attr}` 列（来自 test_only.write_rawdata_sheet）：
  original_name | scene_person | model | ior | scene | pred | target | abs_error | ...

输出
----
`Summary` sheet：attribute | n | pearson_r | spearman_rho | kendall_tau | lin_a | lin_b | lin_rescale_rmse

用法
----
python predict_p/scripts/self_test_metrics.py \
  --xlsx /root/autodl-tmp/deepskin_module/legacy_eval_xxx/ICME_ablation_full_v3_loss_mask/predict_p_CA/results/test_results.xlsx \
  --out /tmp/self_test_metrics.xlsx
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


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
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    xl = pd.ExcelFile(a.xlsx)
    raw_sheets = [s for s in xl.sheet_names if s.startswith("RawData")]
    print(f"[xlsx] sheets={len(xl.sheet_names)} RawData={raw_sheets[:3]}...")

    # P1 修正（审计 2026-12-27）：排除 untrained 头 —— 从 Overall_{attr} 里找 "N/A (untrained"
    untrained_attrs = set()
    for sh in xl.sheet_names:
        if sh.startswith("Overall_"):
            try:
                d = pd.read_excel(xl, sheet_name=sh)
                txt = " ".join(str(v) for v in d.to_numpy().ravel())
                if "untrained" in txt.lower() or "N/A (untrained" in txt:
                    untrained_attrs.add(sh[len("Overall_"):])
            except Exception:  # noqa: BLE001
                pass
    if untrained_attrs:
        print(f"[untrained] 跳过 {len(untrained_attrs)} 个未训练头: {sorted(untrained_attrs)}")

    rows = []
    for s in raw_sheets:
        if s == "RawData":     # 单头总表，跳过（multi-head 有 RawData_{attr}）
            continue
        attr = s[len("RawData_"):]
        if attr in untrained_attrs:
            print(f"[skip] {attr}: untrained 头（Overall 标 N/A）")
            continue
        df = pd.read_excel(xl, sheet_name=s)
        if "pred" not in df.columns or "target" not in df.columns:
            print(f"[skip] {s}: no pred/target")
            continue
        p = pd.to_numeric(df["pred"], errors="coerce").to_numpy()
        t = pd.to_numeric(df["target"], errors="coerce").to_numpy()
        ok = np.isfinite(p) & np.isfinite(t)
        if ok.sum() < 3:
            print(f"[skip] {s}: n={ok.sum()}")
            continue
        a_ls, b_ls = np.polyfit(p[ok], t[ok], 1) if ok.sum() >= 2 else (float("nan"), float("nan"))
        rows.append({
            "attribute": attr, "n": int(ok.sum()),
            "pearson_r": round(_pearson(p[ok], t[ok]), 4),
            "spearman_rho": round(_spearman(p[ok], t[ok]), 4),
            "kendall_tau": round(_kendall(p[ok], t[ok]), 4),
            "lin_a": round(float(a_ls), 4), "lin_b": round(float(b_ls), 4),
            "lin_rescale_rmse": round(_lin_rmse(p[ok], t[ok]), 4),
        })
        print(f"  {attr:20s} n={ok.sum():4d} r={rows[-1]['pearson_r']:.4f} rho={rows[-1]['spearman_rho']:.4f} "
              f"tau={rows[-1]['kendall_tau']:.4f} linRMSE={rows[-1]['lin_rescale_rmse']:.4f}")

    if not rows:
        raise SystemExit("Summary 为空（无 RawData_{attr} 可评）→ 不写空表")
    out = Path(a.out) if a.out else Path(a.xlsx).with_name("self_test_metrics.xlsx")
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        pd.DataFrame(rows).to_excel(w, sheet_name="Summary", index=False)
    print(f"[out] {out}")


if __name__ == "__main__":
    main()
