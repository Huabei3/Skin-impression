"""下载新的 CFD 结果到 output_cfd_new。"""
import os

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
LOCAL = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\output_cfd_new"

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
n = [0]


def walk(remote, local):
    os.makedirs(local, exist_ok=True)
    for entry in sftp.listdir_attr(remote):
        rp, lp = f"{remote}/{entry.filename}", os.path.join(local, entry.filename)
        if entry.st_mode & 0o40000:
            walk(rp, lp)
        else:
            sftp.get(rp, lp)
            n[0] += 1


walk("/root/autodl-tmp/deepskin/predict_p/output_cfd", LOCAL)
sftp.close()
cli.close()
print(f"下载 {n[0]} 个文件 -> {LOCAL}")
