#!/bin/bash
# ============================================================
# instance4 (RTX 5090, 32GB) — Ablation-3: ResNet50 backbone
# ssh -p 48039 root@connect.westb.seetacloud.com
# ============================================================
set -e
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
ATTR_DIR=/root/autodl-tmp/gt

for RACE in SA CA AS AF; do
    echo "======================================================"
    echo "  Ablation-3 ResNet50: $RACE  $(date)"
    echo "======================================================"
    python predict_p/train.py \
        --model-variant v3 \
        --rgb-backbone resnet50 --global-backbone resnet50 \
        --race $RACE \
        --data-root $DATA --gt-excel $GT --output-root $OUT \
        --exp-name ablation_resnet50 \
        --batch-size 64 \
        --multi-head --attributes all --attribute-gt-dir $ATTR_DIR
    echo "===== Ablation-3 $RACE done @ $(date) ====="
done

echo "======================================================"
echo "  instance4 ALL DONE @ $(date)"
echo "======================================================"
