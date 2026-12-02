"""看远端 deepskin 分支与我们本地 HEAD 的关系。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
timeout 300 git fetch git@github.com:Huabei3/Skin-impression.git deepskin:refs/remotes/gh/deepskin 2>&1 | tail -3
echo '--- 远端 deepskin 最近 5 条 ---'
git --no-pager log --oneline -5 refs/remotes/gh/deepskin
echo
echo '--- 本地 HEAD 最近 3 条 ---'
git --no-pager log --oneline -3 HEAD
echo
echo '--- 是否有共同祖先 ---'
git merge-base HEAD refs/remotes/gh/deepskin 2>/dev/null || echo '  无共同祖先（历史不相干）'
echo
echo '--- 差异规模 ---'
echo "remote 有而本地没有: $(git rev-list --count HEAD..refs/remotes/gh/deepskin 2>/dev/null)"
echo "本地有而 remote 没有: $(git rev-list --count refs/remotes/gh/deepskin..HEAD 2>/dev/null)"
"""
i, o, e = cli.exec_command(CMD, timeout=600)
print(o.read().decode("utf-8", "replace"))
cli.close()
