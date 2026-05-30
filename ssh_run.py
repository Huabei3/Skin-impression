#!/usr/bin/env python3
"""通过 paramiko SSH 连接到云实例并执行命令"""

import paramiko
import sys

HOST = "connect.westd.seetacloud.com"
PORT = 53545
USER = "root"
PASSWORD = "VULYLA/HdU6r"

def run_remote_command(cmd, timeout=120):
    """连接远程服务器并执行命令"""
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        print(f"[*] Connecting to {USER}@{HOST}:{PORT} ...")
        client.connect(HOST, port=PORT, username=USER, password=PASSWORD, timeout=15)
        print(f"[+] Connected!")
        
        print(f"[*] Running: {cmd}")
        stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
        
        out = stdout.read().decode('utf-8', errors='replace')
        err = stderr.read().decode('utf-8', errors='replace')
        exit_code = stdout.channel.recv_exit_status()
        
        if out:
            print(out)
        if err:
            print(f"[STDERR] {err}")
        print(f"[*] Exit code: {exit_code}")
        return exit_code, out, err
    except Exception as e:
        print(f"[!] Error: {e}")
        return -1, "", str(e)
    finally:
        client.close()
        print("[*] Disconnected.")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd = " ".join(sys.argv[1:])
    else:
        cmd = "hostname && uname -a && nvidia-smi 2>/dev/null | head -20 || echo 'No GPU / nvidia-smi not found'"
    
    exit_code, out, err = run_remote_command(cmd)
    sys.exit(exit_code)
