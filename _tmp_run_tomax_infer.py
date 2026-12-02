"""云端跑 rendered_2max 推理：A) 四族裔无 if_render；B) SA 带 if_render --render-limit 10。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"

SH = r"""#!/bin/bash
cd /root/autodl-tmp/deepskin || exit 1
PY=/root/miniconda3/envs/deepskin/bin/python
DATA=/root/autodl-tmp
OUT=/root/autodl-tmp/deepskin/predict_p/output
EXP=ablation_delta_lab_v3_beforelossmask
LAB=/root/autodl-tmp/peggy/lab_point_by_name.csv
CKPT=$OUT/$EXP/predict_p_%s/checkpoints/best_model.pth

run_race() {
  RACE=$1; shift
  echo "=== [$(date '+%H:%M:%S')] $EXP / $RACE  $* ==="
  $PY -u predict_p/test_only.py --model-variant v3 \
    --multi-head --attributes all \
    --ablation-lab-center --ablation-loss-type bce_smooth_l1 \
    --ablation-lab-vec --lab-point-csv $LAB \
    --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10 \
    --rgb-backbone simple_cnn --global-backbone simple_cnn \
    --data-root $DATA --output-root $OUT --num-workers 4 \
    --exp-name $EXP --race $RACE \
    --resume $OUT/$EXP/predict_p_$RACE/checkpoints/best_model.pth "$@" 2>&1 | tail -3
  echo "=== [$(date '+%H:%M:%S')] done $RACE ==="
}

# A) 四个族裔，不带 --if_render
for R in SA CA AS AF; do run_race $R; done

# B) SA 带渲染（10 张）
run_race SA --if_render --render-limit 10

echo "ALL DONE"
"""

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=25576, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\a13d\run_tomax_infer.sh", "w", encoding="utf-8", newline="\n") as fh:
    fh.write(SH)
sftp.put(r"C:\Temp\a13d\run_tomax_infer.sh", "/root/autodl-tmp/run_tomax_infer.sh")
sftp.close()

launch = ("chmod +x /root/autodl-tmp/run_tomax_infer.sh; "
          "nohup bash /root/autodl-tmp/run_tomax_infer.sh > /root/autodl-tmp/tomax_infer.log 2>&1 & echo pid=$!; "
          "sleep 15; tail -3 /root/autodl-tmp/tomax_infer.log")
i, o, e = cli.exec_command(launch, timeout=180)
print(o.read().decode("utf-8", "replace"))
cli.close()
