"""下载 4 个 test_results.xlsx + SA 的 pred_pics/check_pics 到本地。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
BASE = "/root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_beforelossmask"
LOCAL = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\beforelossmask_tomax"

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=25576, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
n = 0

# 1) 4 个 test_results.xlsx
for race in ["SA", "CA", "AS", "AF"]:
    rp = f"{BASE}/predict_p_{race}/results/test_results.xlsx"
    lp = os.path.join(LOCAL, f"predict_p_{race}", "results", "test_results.xlsx")
    os.makedirs(os.path.dirname(lp), exist_ok=True)
    sftp.get(rp, lp)
    n += 1
    print(f"  {race}: {os.path.getsize(lp)//1024} KB")

# 2) SA 的 pred_pics / check_pics
for sub in ["pred_pics", "check_pics"]:
    remote_dir = f"{BASE}/predict_p_SA/{sub}"
    local_dir = os.path.join(LOCAL, "predict_p_SA", sub)
    os.makedirs(local_dir, exist_ok=True)
    for fn in sftp.listdir(remote_dir):
        sftp.get(f"{remote_dir}/{fn}", os.path.join(local_dir, fn))
        n += 1

sftp.close()
cli.close()
print(f"\n下载 {n} 个文件 -> {LOCAL}")
