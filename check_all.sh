#!/bin/bash
echo "===== $(date '+%H:%M') ALL INSTANCES STATUS ====="
for inst in "1:49086:westc" "2:24031:westd" "3:50680:westd" "4:31580:weste" "5:54448:westc" "6:52577:westb"; do
  IFS=: read name port host <<< "$inst"
  echo "--- inst$name (port $port) ---"
  ssh -p $port -o StrictHostKeyChecking=no -o ConnectTimeout=8 root@connect.$host.seetacloud.com "
    nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null || echo 'OFFLINE'
    if [ -d /root/autodl-tmp/deepskin/predict_p/output ]; then
      for exp in full_v3_loss_mask ablation_face_only_loss_mask_v3 ablation_concat_loss_mask_v3 ablation_resnet50_loss_mask_v3 full_v1_loss_mask; do
        for race in SA CA AS AF; do
          ckpt=/root/autodl-tmp/deepskin/predict_p/output/\$exp/predict_p_\$race/checkpoints/best_model.pth
          if [ -f \"\$ckpt\" ]; then
            ts=\$(stat -c '%Y' \"\$ckpt\" 2>/dev/null)
            echo \"  \$exp/\$race: \$(ls -lh --time-style='+%m-%d %H:%M' \"\$ckpt\" | awk '{print \$5,\$6,\$7}')\"
          fi
        done
      done
    fi
    ps aux --no-headers 2>/dev/null | grep -E 'train.py|train_test_IQA|train_scut' | grep -v grep | head -3
  " 2>/dev/null
done
echo "===== DONE ====="
