"""提交并推送到 GitHub deepskin 分支（走 SSH）。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
git -c user.name=Huabei3 -c user.email=huabei3@users.noreply.github.com commit -m "A13 to A15 before correction" 2>&1 | head -6
echo '--- log ---'
git --no-pager log --oneline -3
echo
echo '--- push ---'
timeout 600 git push git@github.com:Huabei3/Skin-impression.git HEAD:deepskin 2>&1 | tail -12
echo "rc=$?"
echo
echo '--- 远端分支确认 ---'
timeout 60 git ls-remote --heads git@github.com:Huabei3/Skin-impression.git 2>/dev/null | head -6
"""
i, o, e = cli.exec_command(CMD, timeout=900)
print(o.read().decode("utf-8", "replace"))
cli.close()
