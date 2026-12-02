"""直接读单元格，确认 ori 三列到底写成了什么。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
CODE = r'''
from openpyxl import load_workbook
p = "/root/autodl-tmp/a13_smoke/out_cfd/ablation_lab_vec_v3/predict_p_SA/results/test_results.xlsx"
wb = load_workbook(p, read_only=True)
ws = wb["RawData_01Preference"]
rows = ws.iter_rows(min_row=1, max_row=3, values_only=True)
head = next(rows)
for h in head:
    print(repr(h))
r = next(rows)
for h, v in zip(head, r):
    print(f"  {h:12s} = {v}")
wb.close()
'''
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\a13b\_rc.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\a13b\_rc.py", "/root/autodl-tmp/_rc.py")
sftp.close()
i, o, e = cli.exec_command(
    "cd /root/autodl-tmp/deepskin && /root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_rc.py 2>&1 | tail -25",
    timeout=300)
print(o.read().decode("utf-8", "replace"))
cli.close()
