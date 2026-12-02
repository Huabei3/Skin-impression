import paramiko
import sys

HOST = "connect.westc.seetacloud.com"
PORT = 23984
USER = "root"
PWD = "z+YUx1pM0oKI"

def run(cmd, timeout=180):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    # 使用 login shell 以便 source ~/.bashrc
    full = "source ~/.bashrc >/dev/null 2>&1; " + cmd
    stdin, stdout, stderr = client.exec_command(full, timeout=timeout)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    code = stdout.channel.recv_exit_status()
    print("=== STDOUT ===")
    print(out)
    if err.strip():
        print("=== STDERR ===")
        print(err)
    print("=== EXIT %d ===" % code)
    client.close()

if __name__ == "__main__":
    run(sys.argv[1])
