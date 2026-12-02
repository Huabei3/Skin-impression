import sys, paramiko

HOSTS = {
    "A": ("connect.westc.seetacloud.com", 29584, "UFtjgR/uC+oC"),
    "B": ("connect.westc.seetacloud.com", 23984, "z+YUx1pM0oKI"),
}

tag, cmd = sys.argv[1], sys.argv[2]
host, port, pwd = HOSTS[tag]
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(host, port=port, username="root", password=pwd, timeout=30,
            banner_timeout=30, auth_timeout=30)
stdin, stdout, stderr = cli.exec_command(cmd, timeout=900)
out = stdout.read().decode("utf-8", "replace")
err = stderr.read().decode("utf-8", "replace")
print(out)
if err.strip():
    print("--- STDERR ---")
    print(err)
cli.close()
