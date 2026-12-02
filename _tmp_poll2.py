"""长间隔轮询（每次睡 110s，共 6 次）。"""
import time

import paramiko

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("connect.westb.seetacloud.com", port=25576, username="root",
            password="8X8YapVstn7V", timeout=40)
for k in range(6):
    time.sleep(110)
    i, o, e = cli.exec_command(
        "grep -E '^=== \\[|ALL DONE' /root/autodl-tmp/tomax_infer.log | tail -3; "
        "ls /root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_beforelossmask/predict_p_SA/pred_pics 2>/dev/null | wc -l",
        timeout=180)
    out = o.read().decode("utf-8", "replace").strip()
    print(f"[{k+1}] {out}", flush=True)
    if "ALL DONE" in out:
        break
cli.close()
