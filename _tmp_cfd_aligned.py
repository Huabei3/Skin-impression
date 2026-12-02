"""按 CFD→dskin 映射重跑 12 次（3 实验 × 4 族裔 ckpt），每次只跑对应 CFD 子集。"""
import hashlib

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
PY_LOCAL = r"d:\work\VIVOSkinExpe\deepskin\predict_p\infer_cfd.py"
REMOTE = "/root/autodl-tmp/deepskin/predict_p/infer_cfd.py"
print("md5:", hashlib.md5(open(PY_LOCAL, "rb").read()).hexdigest())

SH = r"""#!/bin/bash
cd /root/autodl-tmp/deepskin || exit 1
PY=/root/miniconda3/envs/deepskin/bin/python
CFD=/root/autodl-tmp/cfd/Images/CFD
OUT=/root/autodl-tmp/deepskin/predict_p/output_cfd
CKPT=/root/autodl-tmp/deepskin/predict_p/output

# dskin 族裔 -> 对应 CFD 族裔
declare -A MAP=( [AS]="AF,AM" [AF]="BF,BM" [SA]="LF,LM" [CA]="WF,WM" )

run() {   # $1=exp  $2=dskin_race  其余为额外 flag
  exp=$1; race=$2; shift 2
  echo "=============================================================="
  echo "[$(date '+%H:%M:%S')] $exp / predict_p_$race  <- CFD ${MAP[$race]}"
  $PY -u predict_p/infer_cfd.py \
    --cfd-root $CFD --exp-name $exp --race-ckpt $race --cfd-nations "${MAP[$race]}" \
    --output-root $OUT --batch-size 16 --num-workers 8 \
    --resume $CKPT/$exp/predict_p_$race/checkpoints/best_model.pth \
    "$@" 2>&1 | grep -E '^\[ckpt|^\[data|^\[prog|^\[out|^\[stat|Error|Traceback|应使用'
}

for R in AS AF SA CA; do
  run ablation_lab_vec_v3 $R --ablation-lab-vec
done
for R in AS AF SA CA; do
  run ablation_delta_lab_v3 $R --ablation-lab-vec --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10 --lab-point-mode face-mean
done
for R in AS AF SA CA; do
  run ablation_delta_l_only_v3 $R --ablation-lab-vec --ablation-delta-lab --lab-delta-channels L --lab-delta-scale 2,8,10 --lab-point-mode face-mean
done
echo "[$(date '+%H:%M:%S')] ALL DONE"
"""

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
sftp.put(PY_LOCAL, REMOTE)
with open(r"C:\Temp\cfd\run_cfd_aligned.sh", "w", encoding="utf-8", newline="\n") as fh:
    fh.write(SH)
sftp.put(r"C:\Temp\cfd\run_cfd_aligned.sh", "/root/autodl-tmp/run_cfd_aligned.sh")
sftp.close()

# 清掉旧的（未按族裔对齐的）输出
cli.exec_command("rm -rf /root/autodl-tmp/deepskin/predict_p/output_cfd")[1].channel.recv_exit_status()

# 先单跑一次 AS 做冒烟
SMOKE = r"""
cd /root/autodl-tmp/deepskin || exit 1
/root/miniconda3/envs/deepskin/bin/python -c "import ast,pathlib;ast.parse(pathlib.Path('predict_p/infer_cfd.py').read_text(encoding='utf-8'));print('ast OK')"
/root/miniconda3/envs/deepskin/bin/python -u predict_p/infer_cfd.py \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD --exp-name ablation_lab_vec_v3 \
  --race-ckpt AS --cfd-nations AF,AM --ablation-lab-vec \
  --output-root /root/autodl-tmp/deepskin/predict_p/output_cfd \
  --batch-size 8 --num-workers 4 \
  --resume /root/autodl-tmp/deepskin/predict_p/output/ablation_lab_vec_v3/predict_p_AS/checkpoints/best_model.pth 2>&1 | tail -10
"""
stdin, stdout, stderr = cli.exec_command(SMOKE, timeout=900)
print("=== 冒烟：AS 族（CFD AF+AM，109 张）===")
print(stdout.read().decode("utf-8", "replace"))
print("rc =", stdout.channel.recv_exit_status())

cli.exec_command("rm -rf /root/autodl-tmp/deepskin/predict_p/output_cfd")[1].channel.recv_exit_status()
launch = ("chmod +x /root/autodl-tmp/run_cfd_aligned.sh; "
          "nohup bash /root/autodl-tmp/run_cfd_aligned.sh > /root/autodl-tmp/cfd_infer.log 2>&1 & echo pid=$!")
stdin, stdout, stderr = cli.exec_command(launch, timeout=60)
print(stdout.read().decode("utf-8", "replace").strip())
cli.close()
