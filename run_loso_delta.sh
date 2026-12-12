#!/bin/bash
# ============================================================
# LOSO (leave-one-model-out) k-fold 训练脚本  —— audit F07
# 用法（云端）:
#   cd /root/autodl-tmp/deepskin
#   bash run_loso.sh CA            # 只跑 CA 的 6 折
#   bash run_loso.sh all           # 4 个人种全部折
#   FOLDS="f02 m02" bash run_loso.sh CA   # 只跑指定折
#
# 每个 fold 是一个独立身份：该模特 35 个场景全部作 test，
# 其 1 个场景作 val，其余模特全部作 train。身份不跨 split。
# ============================================================
set -u

DATA=${DATA:-/root/autodl-tmp}
OUT=${OUT:-/root/autodl-tmp/deepskin/predict_p/output}
EXP=${EXP:-loso_v3_delta_lab}
HOLDOUT_SCENE=${HOLDOUT_SCENE:-rs02}
BS=${BS:-16}
NW=${NW:-4}
SEED=${SEED:-666}
GPU=${GPU:-0}

# 每 race 的身份池（CA/AS 各 6 人，SA/AF 各 4 人）
declare -A POOL=(
  [CA]="f01 f02 f03 m01 m02 m03"
  [AS]="f04 f05 f06 m04 m05 m06"
  [SA]="f07 f08 m07 m08"
  [AF]="f09 f10 m09 m10"
)

cd /root/autodl-tmp/deepskin || { echo "repo not found"; exit 1; }
. /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin

run_race () {
  local RACE=$1
  local FOLDS="${FOLDS:-${POOL[$RACE]}}"
  for FM in $FOLDS; do
    local exp_dir="$OUT/${EXP}/predict_p_${RACE}_${FM}"
    local ckpt="$exp_dir/checkpoints/best_model.pth"
    local done_marker="$exp_dir/results/TRAINING_DONE.json"
    local resume_flag=""

    # F39: 三态判断（不要只看 ckpt 是否存在）
    #   ① 有 TRAINING_DONE.json      -> 本折确已训完，SKIP
    #   ② 没有 DONE 但有 ckpt        -> 中途崩了，从【本折自己的】ckpt 续训
    #   ③ 两者都没有                 -> 从 0 训
    if [ -f "$done_marker" ]; then
      echo "SKIP   $RACE $FM (TRAINING_DONE.json exists)"
      continue
    fi
    if [ -f "$ckpt" ]; then
      echo "RESUME $RACE $FM (no DONE marker, resuming from own ckpt)"
      resume_flag="--resume $ckpt"
    else
      echo "TRAIN  $RACE $FM (from scratch)"
    fi

    echo "=== LOSO train  race=$RACE  holdout=$FM  val_scene=$HOLDOUT_SCENE  $(date '+%F %T') ==="
    CUDA_VISIBLE_DEVICES=$GPU python predict_p/train.py \
      --model-variant v3 \
      --split-mode loso --fold-model "$FM" --holdout-scene "$HOLDOUT_SCENE" \
      --race "$RACE" --multi-head --attributes all \
      --nan-handling loss_mask --multi-head-loss-mask \
      --ablation-lab-center --ablation-lab-vec \
      --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10 \
      --lab-point-csv /root/autodl-tmp/peggy/lab_point_by_name.csv \
      --rgb-backbone simple_cnn --global-backbone simple_cnn \
      --data-root "$DATA" --output-root "$OUT" \
      --gt-excel ${GT:-/root/autodl-tmp/gt/toMax_gt.xlsx} \
      --exp-name "$EXP" --num-workers "$NW" --batch-size "$BS" \
      $resume_flag
  done
}

case "${1:-all}" in
  all) for R in CA AS SA AF; do run_race "$R"; done ;;
  CA|AS|SA|AF) run_race "$1" ;;
  *) echo "usage: bash run_loso.sh [all|CA|AS|SA|AF]"; exit 1 ;;
esac

echo "=== LOSO done  $(date '+%F %T') ==="
