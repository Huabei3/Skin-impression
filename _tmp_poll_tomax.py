"""轮询 toMax 推理进度。"""
import time

import paramiko

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("connect.westb.seetacloud.com", port=25576, username="root",
            password="8X8YapVstn7V", timeout=40)

for k in range(10):
    time.sleep(70)
    i, o, e = cli.exec_command(
        "echo running=$(ps -eo cmd | grep -c '[r]un_tomax_infer.sh'); "
        "grep -E '^===|ALL DONE' /root/autodl-tmp/tomax_infer.log | tail -6; "
        "find /root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_beforelossmask -name 'test_results.xlsx' | wc -l",
        timeout=180)
    out = o.read().decode("utf-8", "replace").strip()
    print(f"--- {k+1} ---\n{out}\n", flush=True)
    if "ALL DONE" in out:
        break
cli.close()
