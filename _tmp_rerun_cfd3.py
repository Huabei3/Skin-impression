"""用 _old 路径的 ckpt 重跑 12 次 CFD 推理（新列结构）。"""
import os
import time

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"

SH = r"""#!/bin/bash
cd /root/autodl-tmp/deepskin || exit 1
PY=/root/miniconda3/envs/deepskin/bin/python
CFD=/root/autodl-tmp/cfd/Images/CFD
OUT=/root/autodl-tmp/deepskin/predict_p/output_cfd
CKPT=/root/autodl-tmp/deepskin/predict_p/output
declare -A MAP=( [AS]="AF,AM" [AF]="BF,BM" [SA]="LF,LM" [CA]="WF,WM" )

run() {
  exp=$1; race=$2; shift 2
  ck=$CKPT/${exp}_old/predict_p_$race/checkpoints/best_model.pth
  echo "[$(date '+%H:%M:%S')] $exp/_old -> predict_p_$race <- CFD ${MAP[$race]}"
  if [ ! -f "$ck" ]; then echo "  MISSING $ck"; return; fi
  $PY -u predict_p/infer_cfd.py --cfd-root $CFD --exp-name $exp --race-ckpt $race \
    --cfd-nations "${MAP[$race]}" --output-root $OUT --batch-size 16 --num-workers 8 \
    --resume "$ck" "$@" 2>&1 | grep -E '^\[ckpt|^\[out|^\[stat|Traceback|Error|MISSING|不存在'
}

for R in AS AF SA CA; do run ablation_lab_vec_v3 $R --ablation-lab-vec; done
for R in AS AF SA CA; do run ablation_delta_lab_v3 $R --ablation-lab-vec --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10 --lab-point-mode face-mean; done
for R in AS AF SA CA; do run ablation_delta_l_only_v3 $R --ablation-lab-vec --ablation-delta-lab --lab-delta-channels L --lab-delta-scale 2,8,10 --lab-point-mode face-mean; done
echo "[$(date '+%H:%M:%S')] ALL DONE"
"""

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\a13b\run_cfd_aligned2.sh", "w", encoding="utf-8", newline="\n") as fh:
    fh.write(SH)
sftp.put(r"C:\Temp\a13b\run_cfd_aligned2.sh", "/root/autodl-tmp/run_cfd_aligned2.sh")
sftp.close()

i, o, e = cli.exec_command(
    "rm -rf /root/autodl-tmp/deepskin/predict_p/output_cfd; "
    "cd /root/autodl-tmp && (nohup bash run_cfd_aligned2.sh > cfd_infer5.log 2>&1 &) ; sleep 2; echo launched",
    timeout=120)
print(o.read().decode("utf-8", "replace").strip())

for _ in range(15):
    time.sleep(35)
    i, o, e = cli.exec_command(
        "echo $(ps -ef | grep -c '[i]nfer_cfd') $(find /root/autodl-tmp/deepskin/predict_p/output_cfd -name 'test_results.xlsx' 2>/dev/null | wc -l)",
        timeout=120)
    p, d = o.read().decode().split()
    print(f"running={p} done={d}", flush=True)
    if p == "0" and d >= 12:
        break
    if p == "0" and d < 12:
        break

i, o, e = cli.exec_command("tail -12 /root/autodl-tmp/cfd_infer5.log", timeout=120)
print(o.read().decode("utf-8", "replace"))

LOCAL_ROOT = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\output_cfd2"
sftp = cli.open_sftp()
n = 0


def walk(remote, local):
    global n
    os.makedirs(local, exist_ok=True)
    for entry in sftp.listdir_attr(remote):
        rp, lp = f"{remote}/{entry.filename}", os.path.join(local, entry.filename)
        if entry.st_mode & 0o40000:
            walk(rp, lp)
        else:
            sftp.get(rp, lp)
            n += 1


walk("/root/autodl-tmp/deepskin/predict_p/output_cfd", LOCAL_ROOT)
sftp.close()
cli.close()
print(f"下载 {n} 个文件 -> {LOCAL_ROOT}")
