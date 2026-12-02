"""下载 test_only.py 并查看 write_rawdata_sheet 与调用处。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
local = r"C:\Temp\a13b\test_only.py"
sftp.get("/root/autodl-tmp/deepskin/predict_p/test_only.py", local)
sftp.close()
print("downloaded", os.path.getsize(local))

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== write_rawdata_sheet ==='
grep -n "def write_rawdata_sheet" -A 16 predict_p/test_only.py
echo
echo '=== 调用处 ==='
grep -n "write_rawdata_sheet(" predict_p/test_only.py
echo
echo '=== lab_point 写入 result 处 ==='
grep -n "result\[.lab_point.\]" -B 3 -A 3 predict_p/test_only.py
echo
echo '=== 导出循环里 pred_lab / gt_lab ==='
sed -n '536,600p' predict_p/test_only.py
"""
i, o, e = cli.exec_command(CMD, timeout=300)
print(o.read().decode("utf-8", "replace"))
cli.close()
