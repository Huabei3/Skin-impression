# -*- coding: utf-8 -*-
"""调试: 验证远程 mkdir + sftp put 单文件。"""
import paramiko, io, sys, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)

# 1. 测试 mkdir
rdir = "/root/autodl-tmp/android_drawable/f01i/app/src/main/res/drawable"
stdin, stdout, stderr = ssh.exec_command(f"mkdir -p '{rdir}' && echo MKDIR_OK && ls -ld '{rdir}'")
print("mkdir:", stdout.read().decode(), stderr.read().decode())

# 2. 测试 exec 后目录是否真的创建
stdin, stdout, stderr = ssh.exec_command(f"ls -la /root/autodl-tmp/android_drawable/")
print("ls autodl-tmp/android_drawable:", stdout.read().decode(), stderr.read().decode())

# 3. sftp put 单文件
sftp = ssh.open_sftp()
lp = r"D:\work\AndroidStudio\f01i\app\src\main\res\drawable\f01ih3k_01.jpg"
rp = f"{rdir}/f01ih3k_01.jpg"
try:
    sftp.put(lp, rp)
    print("put OK")
except Exception as e:
    print("put FAIL:", repr(e))

# 4. 确认文件
stdin, stdout, stderr = ssh.exec_command(f"ls -la '{rdir}/f01ih3k_01.jpg'")
print("ls file:", stdout.read().decode(), stderr.read().decode())

# 5. 检查磁盘空间
stdin, stdout, stderr = ssh.exec_command("df -h /root/autodl-tmp")
print("df:", stdout.read().decode())
sftp.close()
ssh.close()
