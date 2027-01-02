#!/bin/bash
# ICME 传统消融 10 组（终稿表 5.8，去掉"单头"组）
# - legacy 划分（--split-mode legacy）
# - seed 666（暂不做多种子）
# - 每组 × 4 race；exp-name 统一 ICME_ablation_ 前缀（旧 11 个 ablation_* 名字已被占）
# - 输出根：deepskin_module/predict_p/output（不碰旧 deepskin）
#
# 用法：
#   bash run_ablation_traditional.sh            # 4 race × 10 组（40 个任务）
#   RACES="CA" bash run_ablation_traditional.sh  # 只跑 CA
#   EXP_GROUPS="full_v3_loss_mask,vitb16_v3" RACES="CA AS" bash run_ablation_traditional.sh
#   DRY_RUN=1 bash run_ablation_traditional.sh   # 只打印命令不执行
set -u

PROJECT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd) || exit 1
DATA=${DATA:-/root/autodl-tmp}
OUT=${OUT:-$PROJECT/predict_p/output}
GT=${GT:-/root/autodl-tmp/gt30_pair_fix1/toMax_gt.xlsx}
LAB_POINT_CSV=${LAB_POINT_CSV:-/root/autodl-tmp/peggy/lab_point_by_name.csv}
RACES=${RACES:-"CA AS SA AF"}
EXP_GROUPS=${EXP_GROUPS:-"all"}
GPU=${GPU:-0}
NW=${NW:-4}
BS=${BS:-16}
SEED=${SEED:-666}
DRY_RUN=${DRY_RUN:-0}
RESUME=${RESUME:-0}
if [[ "$RESUME" == 1 && ("$EXP_GROUPS" == all || "$EXP_GROUPS" == *[[:space:],]* || "$RACES" == *[[:space:]]*) ]]; then
  echo "Set RACES and EXP_GROUPS to exactly one interrupted job." >&2
  exit 1
fi
PY=${PY:-/root/miniconda3/envs/deepskin/bin/python}

cd "$PROJECT" || exit 1

# 每组的额外参数（用 | 分隔，便于用 EXP_GROUPS 过滤）
declare -A GROUP_ARGS=(
  [full_v3_loss_mask]="--rgb-backbone simple_cnn --global-backbone simple_cnn"
  [lab_center_v3]="--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-lab-center --lab-point-csv $LAB_POINT_CSV"
  [mobilenetv3s_v3]="--rgb-backbone mobilenet_v3_small --rgb-weights imagenet --global-backbone simple_cnn"
  [resnet50_loss_mask_v3]="--rgb-backbone resnet50 --global-backbone simple_cnn"
  # 7.1：必须显式 --rgb-weights imagenet；否则 --rgb-backbone vit_b_16 仍是「随机+冻结」
  [vitb16_v3]="--rgb-backbone vit_b_16 --global-backbone simple_cnn --freeze-backbone --rgb-weights imagenet --batch-size 8"
  [cross_attn_v3]="--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-fusion-type cross_attn"
  [true_cross_attn_v3]="--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-fusion-type true_cross_attn"
  [se_fusion_v3]="--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-fusion-type se_gated"
  [face_only_loss_mask_v3]="--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-face-only"
  [stat_stream_v3]="--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-stat-stream"
)

run_one () {
  local RACE=$1 KEY=$2
  local EXP="ICME_ablation_${KEY}"
  local args_str="${GROUP_ARGS[$KEY]}"
  echo "=== $EXP  race=$RACE  $args_str ==="
  local CMD=("$PY" predict_p/train.py
    --model-variant v3 --split-mode legacy --race "$RACE"
    --formal --multi-head-loss-mask
    --data-root "$DATA" --output-root "$OUT" --gt-excel "$GT"
    --exp-name "$EXP" --num-workers "$NW" --batch-size "$BS" --seed "$SEED")
  # shellcheck disable=SC2206
  CMD+=($args_str)
  if [[ "$RESUME" == 1 ]]; then
    CMD+=(--resume "$OUT/$EXP/predict_p_$RACE/checkpoints/last.pth")
  fi
  if [ "$DRY_RUN" = "1" ]; then
    echo "  (dry-run) CUDA_VISIBLE_DEVICES=$GPU ${CMD[*]}"
    return 0
  fi
  CUDA_VISIBLE_DEVICES=$GPU "${CMD[@]}" || { echo "FAILED: $EXP race=$RACE"; exit 1; }
}

for RACE in $RACES; do
  if [ "$EXP_GROUPS" = "all" ]; then
    for KEY in full_v3_loss_mask lab_center_v3 mobilenetv3s_v3 resnet50_loss_mask_v3 vitb16_v3 \
               cross_attn_v3 true_cross_attn_v3 se_fusion_v3 face_only_loss_mask_v3 stat_stream_v3; do
      run_one "$RACE" "$KEY"
    done
  else
    for KEY in $(echo "$EXP_GROUPS" | tr ',' ' '); do
      [ -n "${GROUP_ARGS[$KEY]+x}" ] || { echo "unknown group: $KEY"; exit 1; }
      run_one "$RACE" "$KEY"
    done
  fi
done
echo "=== all done $(date '+%F %T') ==="
