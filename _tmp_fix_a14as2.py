"""A14/AS 重试：先 num_workers=0，失败则退回 CPU。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

BASE = r"""
cd /root/autodl-tmp/deepskin || exit 1
OUT=/root/autodl-tmp/deepskin/predict_p/output
%s /root/miniconda3/envs/deepskin/bin/python -u predict_p/test_only.py --model-variant v3 \
  --multi-head --attributes all \
  --ablation-lab-center --ablation-loss-type bce_smooth_l1 \
  --ablation-lab-vec --lab-point-csv /root/autodl-tmp/peggy/lab_point_by_name.csv \
  --ablation-delta-lab --lab-delta-channels L --lab-delta-scale 2,8,10 \
  --rgb-backbone simple_cnn --global-backbone simple_cnn \
  --data-root /root/autodl-tmp --gt-excel /root/autodl-tmp/gt/toMax_gt.xlsx \
  --output-root $OUT --num-workers %d \
  --exp-name ablation_delta_l_only_v3 --race AS \
  --resume $OUT/ablation_delta_l_only_v3/predict_p_AS/checkpoints/best_model.pth 2>&1 | tail -5
"""

for label, prefix, nw in [("num_workers=0", "", 0),
                          ("CPU", "CUDA_VISIBLE_DEVICES=''", 0)]:
    print(f"=== 尝试 {label} ===")
    i, o, e = cli.exec_command(BASE % (prefix, nw), timeout=2400)
    out = o.read().decode("utf-8", "replace")
    print(out)
    i2, o2, e2 = cli.exec_command(
        "ls -l /root/autodl-tmp/deepskin/predict_p/output/ablation_delta_l_only_v3/predict_p_AS/results/",
        timeout=60)
    files = o2.read().decode("utf-8", "replace")
    print(files)
    if "test_results.xlsx" in files:
        print(">>> 成功")
        break
cli.close()
