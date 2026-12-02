"""定位：GT 的 L*a*b* 是怎么读进 dataset 的、是否每属性一份；顺便查 git 推送条件。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== 1) dataset.py 里 GT excel 的读取 ==='
grep -n "GT_EXCEL\|sheet_name\|ExcelFile\|L\*\|a\*\|b\*\|l_star\|a_star\|b_star\|attribute_scores\|attribute_gt" predict_p/data/dataset.py | head -40
echo
echo '=== 2) data_item 里与 lab 有关的键 ==='
grep -n "preference_L\|preference_center\|lab_point" predict_p/data/dataset.py | head -20
echo
echo '=== 3) trainer 里 center 目标的复制 ==='
grep -n "repeat(1, len(self._attribute_names))\|_get_center_from_batch\|_attribute_names =" predict_p/trainer.py
echo
echo '=== 4) test_only 里按属性读 GT ==='
grep -n "def load_per_attribute_gt" -A 25 predict_p/test_only.py | head -35
echo
echo '=== 5) git 状态 ==='
git remote -v
git branch --show-current
git log --oneline -3
ls -la ~/.git-credentials ~/.ssh/id_* 2>/dev/null || echo '  no credentials file'
echo
echo '=== 6) 大文件目录 ==='
du -sh predict_p/output output data 2>/dev/null | head
"""
i, o, e = cli.exec_command(CMD, timeout=300)
print(o.read().decode("utf-8", "replace"))
cli.close()
