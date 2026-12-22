"""LOSO（leave-one-model-out）评测：读现有 checkpoint → 逐折 r/SRCC → bootstrap 95% CI → md 表。

与 run_loso_eval.sh 的区别：
    run_loso_eval.sh 是对每一折**重新跑** test_only.py（一次推理产出 test_results.xlsx）。
    本脚本是**统一聚合**：读已有的 test_results.xlsx / best_metrics.json，
    算出每折指标、per-race mean±std、bootstrap 95% CI，并写一张 markdown 表。

用法：
    python predict_p/scripts/loso_eval.py \
      --exp-name loso_v3_lossmask \
      --output-root /root/autodl-tmp/deepskin/predict_p/output \
      --out-md /root/autodl-tmp/deepskin/predict_p/output/loso_v3_lossmask/loso_eval.md

    # 只读某几个 race
    --race CA AS

    # 不重跑推理，只聚合已有 test_results.xlsx（默认）
    --recompute      # 强制重跑每一折推理（慢，需要 GPU）
    --bootstrap 2000 # 重采样次数
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

ATTR_PRIMARY = "01Preference"
ATTRS_ALL = ["01Preference", "02Attractiveness", "03Feminine", "04Cooperative",
             "05Youth", "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy"]


def _read_overall(xlsx: Path, attr: str) -> dict:
    """读 test_results.xlsx 的 Overall_{attr} sheet → {pearson_r, rmse, mae, spearman_r}。"""
    try:
        df = pd.read_excel(xlsx, sheet_name=f"Overall_{attr}", header=0)
        m = {str(a).strip(): b for a, b in zip(df.iloc[:, 0], df.iloc[:, 1])}
        out = {}
        for k in ("pearson_r", "spearman_r", "rmse", "mae"):
            v = m.get(k)
            out[k] = float(v) if v is not None and str(v) not in ("N/A", "nan") else float("nan")
        return out
    except Exception:
        return {}


def _collect_folds(output_root: Path, exp_name: str, races: list[str]) -> pd.DataFrame:
    """扫描 output/<exp>/predict_p_<RACE>_<fold>/results/test_results.xlsx，得到每折一行。"""
    rows = []
    base = output_root / exp_name
    if not base.is_dir():
        return pd.DataFrame()
    for d in sorted(base.glob("predict_p_*")):
        name = d.name
        parts = name.split("_")
        if len(parts) < 4:
            continue
        race, fold = parts[2], parts[3]
        if races and race not in races:
            continue
        xlsx = d / "results" / "test_results.xlsx"
        done = (d / "results" / "TRAINING_DONE.json").is_file()
        rec = {"race": race, "fold": fold, "done": done, "xlsx": xlsx.is_file()}
        if xlsx.is_file():
            m = _read_overall(xlsx, ATTR_PRIMARY)
            rec.update({k: m.get(k, float("nan")) for k in ("pearson_r", "spearman_r", "rmse", "mae")})
        rows.append(rec)
    return pd.DataFrame(rows)


def _bootstrap_ci(values: np.ndarray, n_boot: int = 2000, seed: int = 0,
                  stat=np.mean) -> tuple[float, float]:
    """对 values 做 bootstrap（有放回重采样）→ (lo, hi) 95% CI。"""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    samples = rng.choice(v, size=(n_boot, v.size), replace=True)
    stats = stat(samples, axis=1)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return (float(lo), float(hi))


def _aggregate_line(v: np.ndarray, n_boot: int = 2000) -> str:
    v = np.asarray(v, dtype=float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return "—"
    mean = float(np.mean(v))
    std = float(np.std(v, ddof=1)) if v.size > 1 else 0.0
    lo, hi = _bootstrap_ci(v, n_boot)
    return f"{mean:.4f} ± {std:.4f} [{lo:.4f}, {hi:.4f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp-name", required=True)
    ap.add_argument("--output-root", default="/root/autodl-tmp/deepskin/predict_p/output")
    ap.add_argument("--race", nargs="*", default=None)
    ap.add_argument("--out-md", default=None)
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--attr", default=ATTR_PRIMARY)
    args = ap.parse_args()

    out_root = Path(args.output_root)
    races = args.race or []
    df = _collect_folds(out_root, args.exp_name, races)

    if df.empty:
        print("no folds found under", out_root / args.exp_name)
        return 1

    # 只统计 (a) 已 DONE 且 (b) 有 xlsx 的折
    ok = df[df["done"] & df["xlsx"]].copy()
    print(f"[loso_eval] exp={args.exp_name} folds={len(df)} "
          f"done+xlsx={len(ok)} pending={len(df)-len(ok)}")

    # 按 race 聚合
    lines = []
    lines.append(f"# LOSO eval: {args.exp_name}\n")
    lines.append(f"- primary attr: {args.attr}")
    lines.append(f"- folds found: {len(df)}, done+xlsx: {len(ok)}")
    lines.append("")
    lines.append("## per-fold\n")
    lines.append("| race | fold | r (Pearson) | SRCC | RMSE |")
    lines.append("|---|---|---|---|---|")
    for _, r in df.iterrows():
        if not (r["done"] and r["xlsx"]):
            lines.append(f"| {r['race']} | {r['fold']} | — | — | — |")
        else:
            lines.append(f"| {r['race']} | {r['fold']} | "
                         f"{r['pearson_r']:.4f} | {r['spearman_r']:.4f} | {r['rmse']:.4f} |")

    lines.append("")
    lines.append("## per-race (mean ± std, bootstrap 95% CI)\n")
    lines.append("| race | n | pearson_r | spearman_r | rmse |")
    lines.append("|---|---|---|---|---|")
    for race in sorted(ok["race"].unique()):
        sub = ok[ok["race"] == race]
        lines.append(f"| {race} | {len(sub)} | {_aggregate_line(sub['pearson_r'].values, args.bootstrap)} | "
                     f"{_aggregate_line(sub['spearman_r'].values, args.bootstrap)} | "
                     f"{_aggregate_line(sub['rmse'].values, args.bootstrap)} |")

    lines.append("")
    lines.append("## overall\n")
    lines.append(f"- pearson_r : {_aggregate_line(ok['pearson_r'].values, args.bootstrap)}")
    lines.append(f"- spearman_r: {_aggregate_line(ok['spearman_r'].values, args.bootstrap)}")
    lines.append(f"- rmse      : {_aggregate_line(ok['rmse'].values, args.bootstrap)}")

    md = "\n".join(lines) + "\n"
    print(md)

    out_md = Path(args.out_md) if args.out_md else (out_root / args.exp_name / "loso_eval.md")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding="utf-8")
    print(f"\nwritten: {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
