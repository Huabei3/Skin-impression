#!/usr/bin/env python3
"""SSH 连接脚本 - 使用 paramiko 自动连接云实例"""

import subprocess
import sys
import os

HOST = "connect.westd.seetacloud.com"
PORT = 53545
USER = "root"
PASSWORD = "VULYLA/HdU6r"

def run_remote(cmd, timeout=120):
    """通过 sshpass + ssh 执行远程命令"""
    env = os.environ.copy()
    # 使用 sshpass 如果可用，否则用 expect
    full_cmd = f'ssh -o StrictHostKeyChecking=no -o ConnectTimeout=10 -p {PORT} {USER}@{HOST} "{cmd}"'
    print(f"[CMD] {full_cmd}")
    try:
        result = subprocess.run(
            full_cmd, shell=True, capture_output=True, text=True, timeout=timeout
        )
        print(result.stdout)
        if result.stderr:
            print(f"[STDERR] {result.stderr}")
        return result.returncode
    except subprocess.TimeoutExpired:
        print(f"[TIMEOUT] Command took more than {timeout}s")
        return -1

if __name__ == "__main__":
    cmd = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "hostname && nvidia-smi 2>/dev/null || echo 'No GPU'"
    sys.exit(run_remote(cmd))
