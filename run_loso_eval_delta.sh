#!/bin/bash
# ============================================================
# LOSO k-fold 推理 + 汇总（audit F07 配套）
# 用法:
#   bash run_loso_eval.sh CA
#   bash run_loso_eval.sh all
# 输出: $OUT/$EXP/predict_p_<RACE>_<fold>/results/test_results.xlsx
# 汇总: $OUT/$EXP/loso_summary.md
# ============================================================
set -u

DATA=${DATA:-/root/autodl-tmp}
OUT=${OUT:-/root/autodl-tmp/deepskin/predict_p/output}
EXP=${EXP:-loso_v3_delta_lab}
HOLDOUT_SCENE=${HOLDOUT_SCENE:-rs02}
BS=${BS:-16}
NW=${NW:-4}

declare -A POOL=(
  [CA]="f01 f02 f03 m01 m02 m03"
  [AS]="f04 f05 f06 m04 m05 m06"
  [SA]="f07 f08 m07 m08"
  [AF]="f09 f10 m09 m10"
)

cd /root/autodl-tmp/deepskin || { echo "repo not found"; exit 1; }
. /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin

eval_race () {
  local RACE=$1
  local FOLDS="${FOLDS:-${POOL[$RACE]}}"
  for FM in $FOLDS; do
    local exp_dir="$OUT/${EXP}/predict_p_${RACE}_${FM}"
    local ckpt="$exp_dir/checkpoints/best_model.pth"
    if [ ! -f "$ckpt" ]; then
      echo "MISSING ckpt: $ckpt  (先跑 run_loso.sh)"
      continue
    fi
    echo "=== eval $RACE $FM $(date '+%F %T') ==="
    python predict_p/test_only.py --model-variant v3 \
      --split-mode loso --fold-model "$FM" --holdout-scene "$HOLDOUT_SCENE" \
      --race "$RACE" --multi-head --attributes all \
      --ablation-lab-center --ablation-lab-vec \
      --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10 \
      --lab-point-csv /root/autodl-tmp/peggy/lab_point_by_name.csv \
      --rgb-backbone simple_cnn --global-backbone simple_cnn \
      --data-root "$DATA" --output-root "$OUT" --num-workers "$NW" --batch-size "$BS" \
      --gt-excel ${GT:-/root/autodl-tmp/gt/toMax_gt.xlsx} \
      --exp-name "$EXP" --split test \
      --resume "$ckpt"
  done
}

case "${1:-all}" in
  all) for R in CA AS SA AF; do eval_race "$R"; done ;;
  CA|AS|SA|AF) eval_race "$1" ;;
  *) echo "usage: bash run_loso_eval.sh [all|CA|AS|SA|AF]"; exit 1 ;;
esac

# ---- 汇总 ----
python - <<'PY'
import glob, os, json
import pandas as pd
OUT = os.environ.get("OUT", "/root/autodl-tmp/deepskin/predict_p/output")
EXP = os.environ.get("EXP", "loso_v3_delta_lab")
rows = []
for x in sorted(glob.glob(f"{OUT}/{EXP}/predict_p_*/results/test_results.xlsx")):
    tag = os.path.basename(os.path.dirname(os.path.dirname(x)))  # predict_p_AF_m09
    parts = tag.split("_")
    if len(parts) < 4:
        continue
    race, fold = parts[2], parts[3]
    rec = {"race": race, "fold": fold}
    try:
        df = pd.read_excel(x, sheet_name="Overall_01Preference", header=0)
        m = {str(a).strip(): b for a, b in zip(df.iloc[:, 0], df.iloc[:, 1])}
        rec["r"] = m.get("pearson_r")
        rec["rmse"] = m.get("rmse")
    except Exception as e:
        rec["r"] = None; rec["rmse"] = None
    rows.append(rec)
if not rows:
    raise SystemExit("没有找到 test_results.xlsx，检查推理是否跑完")
d = pd.DataFrame(rows).sort_values(["race", "fold"])
lines = ["# LOSO summary\n", d.to_string(index=False), ""]
lines.append("\n## per-race mean±std\n")
lines.append(d.groupby("race")["r"].agg(["mean", "std", "count"]).round(4).to_string())
lines.append("\n## overall\n")
lines.append(f"r = {d['r'].mean():.4f} ± {d['r'].std():.4f}  (n={len(d)} folds)")
p = f"{OUT}/{EXP}/loso_summary.md"
with open(p, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines))
print(f"\nwritten: {p}")
PY
