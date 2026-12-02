"""重上传 infer_cfd.py，冒烟确认 ori 列正确，然后重跑 12 次并回传。"""
import os
import time

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
LOCAL = r"d:\work\VIVOSkinExpe\deepskin\predict_p\infer_cfd.py"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
sftp.put(LOCAL, "/root/autodl-tmp/deepskin/predict_p/infer_cfd.py")
sftp.close()

SMOKE = r"""
cd /root/autodl-tmp/deepskin || exit 1
/root/miniconda3/envs/deepskin/bin/python -u predict_p/infer_cfd.py \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD --exp-name ablation_lab_vec_v3 \
  --race-ckpt SA --cfd-nations LF --ablation-lab-vec \
  --output-root /root/autodl-tmp/a13_smoke/out_cfd --batch-size 8 --num-workers 4 \
  --resume /root/autodl-tmp/deepskin/predict_p/output/ablation_lab_vec_v3_old/predict_p_SA/checkpoints/best_model.pth 2>&1 | tail -2
/root/miniconda3/envs/deepskin/bin/python - <<'PY'
import pandas as pd
d = pd.read_excel("/root/autodl-tmp/a13_smoke/out_cfd/ablation_lab_vec_v3/predict_p_SA/results/test_results.xlsx",
                  sheet_name="RawData_01Preference")
print(d[["original_name","pred_L","pred_a","pred_b","ori_L","ori_a","ori_b","de00_ori"]].head(3).to_string(index=False))
PY
"""
i, o, e = cli.exec_command(SMOKE, timeout=1200)
print(o.read().decode("utf-8", "replace"))

# 后台重跑 12 次
i, o, e = cli.exec_command(
    "cd /root/autodl-tmp/deepskin && rm -rf predict_p/output_cfd && "
    "nohup bash /root/autodl-tmp/run_cfd_aligned.sh > /root/autodl-tmp/cfd_infer4.log 2>&1 & echo pid=$!",
    timeout=60)
print(o.read().decode("utf-8", "replace").strip())

for _ in range(15):
    time.sleep(35)
    i, o, e = cli.exec_command(
        "ps -ef | grep '[i]nfer_cfd' | wc -l; find /root/autodl-tmp/deepskin/predict_p/output_cfd -name 'test_results.xlsx' | wc -l",
        timeout=120)
    out = o.read().decode().split()
    print("running:", out[0], "done:", out[1], flush=True)
    if out[0] == "0":
        break

# 回传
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
