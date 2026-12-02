"""临时工具：通过 paramiko 在云实例上执行命令 / 传输文件（任务结束可删除）。

用法:
    python _tmp_remote_exec.py run  <local_cmd_file>  [timeout_seconds]
    python _tmp_remote_exec.py put  <local_file> <remote_path>
    python _tmp_remote_exec.py get  <remote_file> <local_path>
"""
import sys
import paramiko

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "connect.westc.seetacloud.com"
PORT = 29584
USER = "root"
PWD = "UFtjgR/uC+oC"


def connect() -> paramiko.SSHClient:
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(
        HOST,
        port=PORT,
        username=USER,
        password=PWD,
        timeout=30,
        banner_timeout=60,
        auth_timeout=60,
    )
    return cli


def run(cmd: str, timeout: int) -> int:
    cli = connect()
    chan = cli.get_transport().open_session()
    chan.settimeout(timeout)
    chan.exec_command(cmd)
    out = b""
    err = b""
    while True:
        if chan.recv_ready():
            out += chan.recv(65536)
        if chan.recv_stderr_ready():
            err += chan.recv_stderr(65536)
        if chan.exit_status_ready() and not chan.recv_ready() and not chan.recv_stderr_ready():
            break
    code = chan.recv_exit_status()
    cli.close()
    sys.stdout.write(out.decode("utf-8", "replace"))
    if err:
        sys.stdout.write("\n----- STDERR -----\n")
        sys.stdout.write(err.decode("utf-8", "replace"))
    sys.stdout.write("\n----- EXIT %d -----\n" % code)
    return 0


def main() -> int:
    mode = sys.argv[1]
    if mode == "run":
        with open(sys.argv[2], "r", encoding="utf-8") as fh:
            cmd = fh.read()
        timeout = int(sys.argv[3]) if len(sys.argv) > 3 else 3600
        return run(cmd, timeout)

    cli = connect()
    sftp = cli.open_sftp()
    if mode == "put":
        sftp.put(sys.argv[2], sys.argv[3])
        print("uploaded %s -> %s" % (sys.argv[2], sys.argv[3]))
    elif mode == "get":
        import os

        localdir = os.path.dirname(os.path.abspath(sys.argv[3]))
        os.makedirs(localdir, exist_ok=True)
        sftp.get(sys.argv[2], sys.argv[3])
        print("downloaded %s -> %s" % (sys.argv[2], sys.argv[3]))
    sftp.close()
    cli.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
