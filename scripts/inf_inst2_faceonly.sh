#!/bin/bash
# Instance 2: Ablation-1 FaceOnly — inference for all 4 races
set -e
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
ATTR_DIR=/root/autodl-tmp/gt

for RACE in SA CA AS AF; do
    CKPT="$OUT/ablation_face_only/predict_p_$RACE/checkpoints/best_model.pth"
    if [ ! -f "$CKPT" ]; then
        echo "[FaceOnly][$RACE] SKIP — no checkpoint at $CKPT"
        continue
    fi
    echo "[FaceOnly][$RACE] Launching inference (log=/tmp/inf_faceonly_$RACE.log)"
    nohup bash -c "python predict_p/test_only.py \
        --model-variant v3 --rgb-backbone simple_cnn --global-backbone simple_cnn \
        --race \$RACE --data-root \$DATA --gt-excel \$GT --output-root \$OUT \
        --exp-name ablation_face_only --ablation-face-only \
        --multi-head --attributes all --attribute-gt-dir \$ATTR_DIR \
        --resume \$CKPT" > /tmp/inf_faceonly_\$RACE.log 2>&1 &
    sleep 3
done
echo "[Instance2 FaceOnly] All inference jobs submitted"
