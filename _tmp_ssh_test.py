"""测试云端到 GitHub 的 SSH 认证，并看能否直接 push。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
echo '=== ssh -T git@github.com ==='
timeout 30 ssh -o StrictHostKeyChecking=no -o BatchMode=yes -i ~/.ssh/id_ed25519 -T git@github.com 2>&1 | head -3
echo
echo '=== ssh -T (id_rsa_github) ==='
timeout 30 ssh -o StrictHostKeyChecking=no -o BatchMode=yes -i ~/.ssh/id_rsa_github -T git@github.com 2>&1 | head -3
echo
echo '=== ssh config ==='
cat ~/.ssh/config 2>/dev/null | head -20 || echo '  (no config)'
"""
i, o, e = cli.exec_command(CMD, timeout=180)
print(o.read().decode("utf-8", "replace"))
cli.close()
