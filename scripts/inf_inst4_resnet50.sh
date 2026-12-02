#!/bin/bash
# Instance 4: Ablation-3 ResNet50 — inference for all 4 races
set -e
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
ATTR_DIR=/root/autodl-tmp/gt

for RACE in SA CA AS AF; do
    CKPT="$OUT/ablation_resnet50/predict_p_$RACE/checkpoints/best_model.pth"
    if [ ! -f "$CKPT" ]; then
        echo "[ResNet50][$RACE] SKIP — no checkpoint at $CKPT"
        continue
    fi
    echo "[ResNet50][$RACE] Launching inference (log=/tmp/inf_resnet50_$RACE.log)"
    nohup bash -c "python predict_p/test_only.py \
        --model-variant v3 --rgb-backbone resnet50 --global-backbone resnet50 \
        --race \$RACE --data-root \$DATA --gt-excel \$GT --output-root \$OUT \
        --exp-name ablation_resnet50 --batch-size 64 \
        --multi-head --attributes all --attribute-gt-dir \$ATTR_DIR \
        --resume \$CKPT" > /tmp/inf_resnet50_\$RACE.log 2>&1 &
    sleep 3
done
echo "[Instance4 ResNet50] All inference jobs submitted"
