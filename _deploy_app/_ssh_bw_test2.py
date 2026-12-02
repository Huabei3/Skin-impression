# -*- coding: utf-8 -*-
"""带宽优化测试:
1) sftp MAX_REQUEST_SIZE=1MB
2) exec channel 流式 cat > 传 5MB 测试文件
"""
import paramiko, io, sys, os, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

# 构造 8MB 测试文件
tmp = r"d:\work\VIVOSkinExpe\deepskin\_deploy_app\_bw_test_8mb.bin"
with open(tmp, "wb") as f:
    f.write(b"x" * (8 << 20))
sz = os.path.getsize(tmp)

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)

# --- 方法1: sftp 默认 ---
sftp = ssh.open_sftp()
t0 = time.time()
sftp.put(tmp, "/root/autodl-tmp/_bw_t1.bin")
el = time.time() - t0
print(f"[1] sftp 默认          : {sz/1e6:.0f}MB {el:.1f}s -> {sz/1e6/el:.1f} MB/s")
sftp.close()

# --- 方法2: sftp MAX_REQUEST_SIZE 提升 ---
sftp = ssh.open_sftp()
try:
    old = sftp.MAX_REQUEST_SIZE
    sftp.MAX_REQUEST_SIZE = 1 << 20
    print(f"    MAX_REQUEST_SIZE: {old} -> {sftp.MAX_REQUEST_SIZE}")
    t0 = time.time()
    sftp.put(tmp, "/root/autodl-tmp/_bw_t2.bin")
    el = time.time() - t0
    print(f"[2] sftp MAX=1MB      : {sz/1e6:.0f}MB {el:.1f}s -> {sz/1e6/el:.1f} MB/s")
except Exception as e:
    print("[2] 失败:", repr(e))
sftp.close()

# --- 方法3: exec channel cat > ---
t0 = time.time()
stdin, stdout, stderr = ssh.exec_command("cat > /root/autodl-tmp/_bw_t3.bin")
with open(tmp, "rb") as f:
    while True:
        chunk = f.read(1 << 20)
        if not chunk:
            break
        stdin.write(chunk)
stdin.channel.shutdown_write()
stdout.read()
err = stderr.read().decode()
el = time.time() - t0
print(f"[3] exec cat 管道     : {sz/1e6:.0f}MB {el:.1f}s -> {sz/1e6/el:.1f} MB/s" + (f"  ERR:{err[:100]}" if err else ""))

ssh.close()
os.remove(tmp)
print("done")
