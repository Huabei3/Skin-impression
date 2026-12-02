"""临时脚本：SSH 管理云实例。用法:
  python _ssh_remote.py exec host port user pass "command"
  python _ssh_remote.py put  host port user pass local remote
"""
import sys
import paramiko

mode = sys.argv[1]
host, port, user, pwd = sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(host, port=port, username=user, password=pwd, timeout=30)

if mode == "exec":
    cmd = sys.argv[6]
    stdin, stdout, stderr = cli.exec_command(cmd, timeout=3600)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    print("=== STDOUT ===")
    print(out)
    print("=== STDERR ===")
    print(err)
elif mode == "put":
    local, remote = sys.argv[6], sys.argv[7]
    sftp = cli.open_sftp()
    sftp.put(local, remote)
    sftp.close()
    print("=== UPLOADED ===")
    print(local, "->", remote)
cli.close()
