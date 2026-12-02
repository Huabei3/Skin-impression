# -*- coding: utf-8 -*-
"""计算 AndroidStudio drawable 全量大小 + 检查云上是否有 drawable/phase2 其他数据。"""
import os, sys, io, paramiko
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

root = r"D:\work\AndroidStudio"
models = sorted([t for t in os.listdir(root)
                 if len(t) == 4 and t[0] in "fm" and t[1:3].isdigit() and t[3] in "ir"])
total_jpg = 0
total_bytes = 0
per = {}
for m in models:
    d = os.path.join(root, m, "app", "src", "main", "res", "drawable")
    if not os.path.isdir(d):
        per[m] = (0, 0)
        continue
    n = sum(1 for f in os.listdir(d) if f.lower().endswith(".jpg"))
    b = sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d) if f.lower().endswith(".jpg"))
    per[m] = (n, b)
    total_jpg += n
    total_bytes += b

print(f"model 工程数: {len(models)}")
print(f"drawable 总 jpg: {total_jpg}")
print(f"总大小: {total_bytes/1e9:.2f} GB")
# 抽样几个工程
for m in ["f01i", "f04i", "m01i", "m10r"]:
    print(f"  {m}: {per[m][0]} jpg, {per[m][1]/1e6:.1f} MB")

# 云上探测是否有 AndroidStudio/drawable 数据
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("connect.westc.seetacloud.com", port=54536, username="root",
            password="HfzVla8XwNaD", timeout=30)
cmd = ("echo '=== 云上 autodl-tmp 顶层 ==='; ls /root/autodl-tmp/; "
       "echo; echo '=== find drawable ==='; find /root/autodl-tmp -maxdepth 4 -type d -name 'drawable' 2>/dev/null; "
       "echo; echo '=== find AndroidStudio ==='; find /root -maxdepth 3 -type d -iname '*AndroidStudio*' 2>/dev/null")
stdin, stdout, stderr = ssh.exec_command(cmd)
print("\n" + stdout.read().decode("utf-8", "replace"))
print(stderr.read().decode("utf-8", "replace"))
ssh.close()
