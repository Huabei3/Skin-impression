"""提交修正并推送。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
git add predict_p/data/dataset.py predict_p/trainer.py predict_p/test_only.py predict_p/infer_cfd.py
git -c user.name=Huabei3 -c user.email=huabei3@users.noreply.github.com \
  commit -m "fix: per-attribute lab_center target (toMax_gt_{attr}) + RawData ori_Lab/de00 columns" 2>&1 | head -4
git --no-pager log --oneline -3
echo '--- push ---'
timeout 600 git push git@github.com:Huabei3/Skin-impression.git HEAD:deepskin 2>&1 | tail -4
"""
i, o, e = cli.exec_command(CMD, timeout=900)
print(o.read().decode("utf-8", "replace"))
cli.close()
