"""rebase 到 gh/deepskin 后推送。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== 远端那条 commit 动了什么 ==='
git --no-pager show --stat --oneline refs/remotes/gh/deepskin | head -8
echo
echo '=== rebase ==='
git -c user.name=Huabei3 -c user.email=huabei3@users.noreply.github.com rebase refs/remotes/gh/deepskin 2>&1 | tail -6
rc=$?
echo "rebase rc=$rc"
if [ $rc -ne 0 ]; then
  echo '--- 冲突文件 ---'
  git status --short | head
  git rebase --abort
  echo '已回滚 rebase'
  exit 0
fi
echo
echo '--- rebase 后 log ---'
git --no-pager log --oneline -6
echo
echo '=== push ==='
timeout 600 git push git@github.com:Huabei3/Skin-impression.git HEAD:deepskin 2>&1 | tail -6
"""
i, o, e = cli.exec_command(CMD, timeout=900)
print(o.read().decode("utf-8", "replace"))
cli.close()
