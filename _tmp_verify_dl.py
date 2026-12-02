"""核对 toMax 结果列 + 下载 test_results.xlsx 与 pred_pics/check_pics。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
BASE = "/root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_beforelossmask"
LOCAL = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\beforelossmask_tomax"

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=25576, username="root", password=PWD, timeout=40)

CODE = r'''
import pandas as pd
p = "/root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_beforelossmask/predict_p_SA/results/test_results.xlsx"
d = pd.read_excel(p, sheet_name="RawData_01Preference")
print("columns:", list(d.columns))
print(d.head(2)[["original_name","pred","target","pred_L","pred_a","pred_b",
                  "ori_L","ori_a","ori_b","de00_ori",
                  "target_L","target_a","target_b","de00_target"]].to_string(index=False))
# 与 05Youth 对比，确认逐属性不同
d2 = pd.read_excel(p, sheet_name="RawData_05Youth")
print("\n05Youth 前 2 行:")
print(d2.head(2)[["pred_L","pred_a","pred_b","ori_a","target_a","de00_ori","de00_target"]].to_string(index=False))
'''
sftp = cli.open_sftp()
with open(r"C:\Temp\a13d\_vd.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\a13d\_vd.py", "/root/autodl-tmp/_vd.py")
sftp.close()
i, o, e = cli.exec_command(
    "cd /root/autodl-tmp/deepskin && /root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_vd.py 2>&1 | tail -10",
    timeout=600)
print(o.read().decode("utf-8", "replace"))
cli.close()
