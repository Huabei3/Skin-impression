#!/bin/bash
# Instance 1: Baseline V3 (multi-head) — inference for all 4 races
set -e
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
ATTR_DIR=/root/autodl-tmp/gt

for RACE in SA CA AS AF; do
    CKPT="$OUT/baseline/predict_p_$RACE/checkpoints/best_model.pth"
    if [ ! -f "$CKPT" ]; then
        echo "[Baseline][$RACE] SKIP — no checkpoint at $CKPT"
        continue
    fi
    echo "[Baseline][$RACE] Launching inference (log=/tmp/inf_baseline_$RACE.log)"
    nohup bash -c "python predict_p/test_only.py \
        --model-variant v3 --rgb-backbone simple_cnn --global-backbone simple_cnn \
        --race \$RACE --data-root \$DATA --gt-excel \$GT --output-root \$OUT \
        --exp-name baseline --multi-head --attributes all --attribute-gt-dir \$ATTR_DIR \
        --resume \$CKPT" > /tmp/inf_baseline_\$RACE.log 2>&1 &
    sleep 3
done
echo "[Instance1 Baseline] All inference jobs submitted"
