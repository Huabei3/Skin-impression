#!/bin/bash
# V1 架构推理（当前 inst2/3/4/5 训练的模型）
PYTHON=/root/miniconda3/envs/deepskin/bin/python
DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
LOG_BASE="$OUT/inference_v1_logs"
mkdir -p "$LOG_BASE"

log() { echo "[$(date '+%H:%M:%S')] $1" | tee -a "$LOG_BASE/inference_all.log"; }

run() {
    local exp="$1" race="$2" extra="$3"
    local ckpt="$OUT/$exp/predict_p_$race/checkpoints/best_model.pth"
    [ -f "$ckpt" ] || { log "SKIP $exp/$race"; return; }
    log "START $exp/$race"
    $PYTHON predict_p/test_only.py --model-variant v1 --race "$race" \
        --data-root "$DATA" --gt-excel "$GT" --output-root "$OUT" \
        --exp-name "$exp" --resume "$ckpt" --multi-head --attributes all \
        --num-workers 4 $extra \
        >> "$LOG_BASE/${exp}_${race}.log" 2>&1
    log "DONE  $exp/$race"
}

cd /root/autodl-tmp/deepskin

log "==== ablation_face_only_loss_mask ===="
run ablation_face_only_loss_mask SA "--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-face-only"
run ablation_face_only_loss_mask CA "--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-face-only"
run ablation_face_only_loss_mask AS "--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-face-only"

log "==== ablation_concat_loss_mask ===="
run ablation_concat_loss_mask SA "--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-fusion-type concat"
run ablation_concat_loss_mask CA "--rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-fusion-type concat"

log "==== ablation_resnet50_loss_mask ===="
run ablation_resnet50_loss_mask SA "--rgb-backbone resnet50 --global-backbone simple_cnn"
run ablation_resnet50_loss_mask CA "--rgb-backbone resnet50 --global-backbone simple_cnn"

log "==== ALL DONE ===="
