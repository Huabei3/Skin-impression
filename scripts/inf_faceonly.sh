#!/bin/bash
for R in CA AS SA AF; do
    . /root/miniconda3/etc/profile.d/conda.sh
    conda activate deepskin
    python predict_p/test_only.py \
        --model-variant v3 --rgb-backbone simple_cnn --global-backbone simple_cnn \
        --race $R --data-root /root/autodl-tmp \
        --gt-excel /root/autodl-tmp/gt/toMax_gt_01Preference.xlsx \
        --output-root /root/autodl-tmp/deepskin/predict_p/output \
        --exp-name ablation_face_only --multi-head --attributes all \
        --attribute-gt-dir /root/autodl-tmp/gt \
        --resume /root/autodl-tmp/deepskin/predict_p/output/ablation_face_only/predict_p_${R}/checkpoints/best_model.pth \
        > /tmp/inf_faceonly_${R}.log 2>&1
    echo "[$(date)] faceonly/$R done"
done
echo "=== ALL faceonly DONE ==="