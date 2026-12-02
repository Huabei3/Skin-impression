"""下载 dataset.py / trainer.py 并打印待改区域。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
os.makedirs(r"C:\Temp\a13b", exist_ok=True)
for f in ["data/dataset.py", "trainer.py"]:
    local = os.path.join(r"C:\Temp\a13b", os.path.basename(f))
    sftp.get(f"/root/autodl-tmp/deepskin/predict_p/{f}", local)
    print("downloaded", local, os.path.getsize(local))
sftp.close()

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== trainer _get_center_from_batch / mask ==='
sed -n '155,225p' predict_p/trainer.py
echo
echo '=== dataset __getitem__ out 区 ==='
sed -n '960,1000p' predict_p/data/dataset.py
echo
echo '=== dataset create_data_loaders 构造处 ==='
sed -n '1085,1100p' predict_p/data/dataset.py
"""
i, o, e = cli.exec_command(CMD, timeout=300)
print(o.read().decode("utf-8", "replace"))
cli.close()
