#!/bin/bash
for R in CA AS SA AF; do
    . /root/miniconda3/etc/profile.d/conda.sh
    conda activate deepskin
    python predict_p/test_only.py \
        --model-variant v3 --rgb-backbone simple_cnn --global-backbone simple_cnn \
        --race $R --data-root /root/autodl-tmp \
        --gt-excel /root/autodl-tmp/gt/toMax_gt_01Preference.xlsx \
        --output-root /root/autodl-tmp/deepskin/predict_p/output \
        --exp-name ablation_concat --multi-head --attributes all \
        --attribute-gt-dir /root/autodl-tmp/gt \
        --resume /root/autodl-tmp/deepskin/predict_p/output/ablation_concat/predict_p_${R}/checkpoints/best_model.pth \
        > /tmp/inf_concat_${R}.log 2>&1
    echo "[$(date)] concat/$R done"
done
echo "=== ALL concat DONE ==="