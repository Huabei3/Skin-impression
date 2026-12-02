"""补跑 A14/AS（上次 CUDA error），然后再生成一次汇总。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

print("=== 上一轮日志（A14 AS/AF） ===")
i, o, e = cli.exec_command("tail -18 /root/autodl-tmp/tomax_missing.log", timeout=120)
print(o.read().decode("utf-8", "replace"))

print("=== GPU ===")
i, o, e = cli.exec_command("nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader", timeout=60)
print(o.read().decode("utf-8", "replace"))

print("=== 重跑 A14 / AS ===")
cmd = r"""
cd /root/autodl-tmp/deepskin || exit 1
OUT=/root/autodl-tmp/deepskin/predict_p/output
/root/miniconda3/envs/deepskin/bin/python -u predict_p/test_only.py --model-variant v3 \
  --multi-head --attributes all \
  --ablation-lab-center --ablation-loss-type bce_smooth_l1 \
  --ablation-lab-vec --lab-point-csv /root/autodl-tmp/peggy/lab_point_by_name.csv \
  --ablation-delta-lab --lab-delta-channels L --lab-delta-scale 2,8,10 \
  --rgb-backbone simple_cnn --global-backbone simple_cnn \
  --data-root /root/autodl-tmp --gt-excel /root/autodl-tmp/gt/toMax_gt.xlsx \
  --output-root $OUT --num-workers 4 \
  --exp-name ablation_delta_l_only_v3 --race AS \
  --resume $OUT/ablation_delta_l_only_v3/predict_p_AS/checkpoints/best_model.pth 2>&1 | tail -6
ls -l $OUT/ablation_delta_l_only_v3/predict_p_AS/results/
"""
i, o, e = cli.exec_command(cmd, timeout=1800)
print(o.read().decode("utf-8", "replace"))
print("rc =", o.channel.recv_exit_status())
cli.close()
