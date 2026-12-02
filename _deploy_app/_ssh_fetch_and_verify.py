# -*- coding: utf-8 -*-
"""回传 inst1 smoke xlsx，并与 MATLAB verify_app_test_out.xlsx 逐值核对。"""
import paramiko, os, sys
import pandas as pd
import numpy as np

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"
REMOTE_XLSX = "/root/autodl-tmp/render_code/I_render_stimuli_python/_tmp_out/compare_phase12_app_smoke.xlsx"
LOCAL_XLSX = r"d:\work\VIVOSkinExpe\deepskin\_deploy_app\_smoke_download.xlsx"
MATLAB_XLSX = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\verify_app_test_out.xlsx"

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    sftp = ssh.open_sftp()
    print("=== 回传 smoke xlsx ===")
    sftp.get(REMOTE_XLSX, LOCAL_XLSX)
    print(f"  -> {LOCAL_XLSX}")
    sftp.close()
    ssh.close()

    # ---- 对比 ----
    print("\n=== 对比: smoke (云上) vs MATLAB 参考 ===")
    mat = pd.read_excel(MATLAB_XLSX, sheet_name=None)
    smk = pd.read_excel(LOCAL_XLSX, sheet_name=None)
    print(f"MATLAB sheets: {list(mat.keys())}")
    print(f"smoke sheets:  {list(smk.keys())}")

    # MATLAB 参考一般只有一个汇总 sheet；smoke 有 41 个 sheet(40 model + 汇总)
    mat_df = list(mat.values())[0]
    print("\nMATLAB 参考结构:")
    print(mat_df.head(10).to_string())
    print("columns:", list(mat_df.columns))

if __name__ == "__main__":
    main()
