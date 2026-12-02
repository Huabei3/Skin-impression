# -*- coding: utf-8 -*-
"""检查云上 toMax_full / render_code 是否有 drawable 同源数据。"""
import paramiko, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("connect.westc.seetacloud.com", port=54536, username="root",
            password="HfzVla8XwNaD", timeout=30)

cmds = [
    ("toMax_full 顶层", "ls /root/autodl-tmp/toMax_full/ | head -30"),
    ("toMax_full 结构", "find /root/autodl-tmp/toMax_full -maxdepth 2 -type d | head -40"),
    ("toMax_full jpg 数", "find /root/autodl-tmp/toMax_full -name '*.jpg' | wc -l"),
    ("render_code 顶层", "ls /root/autodl-tmp/render_code/"),
    ("render_code 下所有 jpg 数", "find /root/autodl-tmp/render_code -name '*.jpg' | wc -l"),
    ("找 f01ih3k_01.jpg", "find /root/autodl-tmp -name 'f01ih3k_01.jpg' | head -10"),
    ("找 H3K_01[59.1009", "find /root/autodl-tmp -name 'H3K_01*' | head -10"),
    ("zip 内容预览", "unzip -l /root/autodl-tmp/I_render_stimuli_python.zip | head -20"),
]
for title, cmd in cmds:
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=120)
    out = stdout.read().decode("utf-8", "replace")
    print(f"=== {title} ===")
    print(out if out.strip() else "  (空)")
ssh.close()
