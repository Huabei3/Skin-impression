#!/bin/bash
echo "===== $(date '+%H:%M') STATUS ====="
nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader
echo "--- checkpoints ---"
for exp in full_v3_loss_mask ablation_face_only_loss_mask_v3 ablation_concat_loss_mask_v3 ablation_resnet50_loss_mask_v3; do
  for race in SA CA AS AF; do
    ckpt="/root/autodl-tmp/deepskin/predict_p/output/$exp/predict_p_$race/checkpoints/best_model.pth"
    if [ -f "$ckpt" ]; then
      echo "  $exp / $race : $(stat -c '%y' "$ckpt" | cut -d. -f1)"
    fi
  done
done
echo "--- processes ---"
ps aux | grep -E "train.py|train_test_IQA|train_scut" | grep -v grep
