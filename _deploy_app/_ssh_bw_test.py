# -*- coding: utf-8 -*-
"""带宽测试: 单文件大文件 sftp put 测纯带宽。"""
import paramiko, io, sys, os, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

# 找 f01i drawable 里最大的文件
d = r"D:\work\AndroidStudio\f01i\app\src\main\res\drawable"
fs = sorted(os.listdir(d))
big = max((os.path.join(d, f) for f in fs), key=os.path.getsize)
sz = os.path.getsize(big)
print(f"最大文件: {os.path.basename(big)} {sz/1e6:.1f}MB")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
sftp = ssh.open_sftp()
t0 = time.time()
sftp.put(big, "/root/autodl-tmp/_bw_test.jpg")
el = time.time() - t0
print(f"单文件 {sz/1e6:.1f}MB 耗时 {el:.1f}s -> {sz/1e6/el:.1f} MB/s")
sftp.close()
ssh.close()
