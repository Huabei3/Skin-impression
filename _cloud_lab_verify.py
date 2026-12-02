"""上传 mat 目录/CSV/脚本到云端 deepskin 项目并运行 GT L* 验证。"""
import os
import sys
import time

import paramiko

HOST = "connect.westc.seetacloud.com"
PORT = 29584
PWD = "UFtjgR/uC+oC"
PY = "/root/miniconda3/envs/deepskin/bin/python"

LOCAL = r"D:\work\VIVOSkinExpe\deepskin"
RS = "/root/autodl-tmp/deepskin"
R_PEGGY = f"{RS}/peggy"
R_GT = "/root/autodl-tmp/gt"

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)


def run(cmd, timeout=3600):
    _, so, se = cli.exec_command(cmd, timeout=timeout)
    out = so.read().decode("utf-8", "replace")
    err = se.read().decode("utf-8", "replace")
    rc = so.channel.recv_exit_status()
    return rc, out, err


rc, out, err = run(f"mkdir -p {R_PEGGY} {R_GT}; "
                   f"cp -f /root/autodl-tmp/peggy/Peggy_VIVO_table.mat {R_PEGGY}/; "
                   f"cp -f /root/autodl-tmp/peggy/Peggy_VIVO_table.mat {RS}/; "
                   f"md5sum {R_PEGGY}/Peggy_VIVO_table.mat {RS}/Peggy_VIVO_table.mat; "
                   f"ls -la {R_PEGGY}")
print(out, err)

sftp = cli.open_sftp()
files = [
    (os.path.join(LOCAL, "_peggy_export", "peggy_lab_values.csv"), f"{R_PEGGY}/peggy_lab_values.csv"),
    (os.path.join(LOCAL, "_peggy_export", "peggy_lab_centers.csv"), f"{R_PEGGY}/peggy_lab_centers.csv"),
    (os.path.join(LOCAL, "predict_p", "scripts", "verify_gt_lab_vs_fit_table.py"),
     f"{RS}/predict_p/scripts/verify_gt_lab_vs_fit_table.py"),
]
for lp, rp in files:
    t0 = time.time()
    sftp.put(lp, rp)
    st = sftp.stat(rp)
    print(f"put {os.path.basename(lp)} -> {rp}  {st.st_size/1e6:.2f} MB  {time.time()-t0:.1f}s")
sftp.close()

cmd = (f"cd {RS} && {PY} predict_p/scripts/verify_gt_lab_vs_fit_table.py "
       f"--gt-dir {R_GT} "
       f"--lab-csv {R_PEGGY}/peggy_lab_values.csv "
       f"--center-csv {R_PEGGY}/peggy_lab_centers.csv "
       f"--out {R_GT}/lab_verify_report.xlsx --tol 1.0")
rc, out, err = run(cmd, timeout=7200)
print(f"===== rc={rc} =====")
print(out)
if err.strip():
    print("--- STDERR ---")
    print(err[-3000:])
cli.close()
