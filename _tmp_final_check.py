"""确认 train.py 会把 ATTRIBUTE_HEAD_NAMES / ATTRIBUTE_GT_DIR 写进 config，并出 diff 统计。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=port if False else 25576, username="root", password=PWD, timeout=40)
CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== train.py: ATTRIBUTE_HEAD_NAMES / ATTRIBUTE_GT_DIR 写入 ==='
grep -n "ATTRIBUTE_HEAD_NAMES\|ATTRIBUTE_GT_DIR\|args.attributes" predict_p/train.py | head -10
echo
echo '=== diff 统计 ==='
git --no-pager diff --stat -- predict_p/data/dataset.py predict_p/trainer.py predict_p/test_only.py predict_p/infer_cfd.py
echo
echo '=== 关键新增块（dataset 加载 + trainer 目标）==='
git --no-pager diff -U1 -- predict_p/trainer.py | head -45
"""
i, o, e = cli.exec_command(CMD, timeout=300)
print(o.read().decode("utf-8", "replace"))
cli.close()
