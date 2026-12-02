"""对比 A13 / A15 在 CFD 冒烟上的「渲染位移强度」de00_ori 与回灌 Δ。"""
import paramiko

CODE = r'''
import pandas as pd
for exp, root in [("A13", "/root/autodl-tmp/a13_smoke/r1root/ablation_delta_lab_v3_beforelossmask/predict_p_AS"),
                  ("A15", "/root/autodl-tmp/a13_smoke/r1root_a15/ablation_lab_vec_v3_beforelossmask/predict_p_AS")]:
    p = f"{root}/results/test_results.xlsx"
    try:
        d = pd.read_excel(p, sheet_name="RawData_01Preference")
        print(f"{exp}: pred_L={d['pred_L'].mean():.2f} ori_L={d['ori_L'].mean():.2f} "
              f"|de00_ori|={d['de00_ori'].mean():.2f} pred={d['pred'].mean():.4f}")
    except Exception as ex:
        print(exp, "ERR", ex)
'''
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("connect.westb.seetacloud.com", port=25576, username="root",
            password="8X8YapVstn7V", timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\a13d\_cs.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\a13d\_cs.py", "/root/autodl-tmp/_cs.py")
sftp.close()
i, o, e = cli.exec_command(
    "cd /root/autodl-tmp/deepskin && /root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_cs.py 2>&1 | tail -4",
    timeout=600)
print(o.read().decode("utf-8", "replace"))
cli.close()
