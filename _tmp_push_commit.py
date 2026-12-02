"""提交代码 + xlsx（排除 mat/csv/图片/pth）并推送到 GitHub deepskin 分支。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== .gitignore 是否已忽略 output / 大文件 ==='
git check-ignore -v predict_p/output/ablation_delta_lab_v3 2>/dev/null || echo '  output 未被忽略'
grep -nE "mat|csv|output|xlsx" .gitignore || echo '  (.gitignore 无相关规则)'
echo
echo '=== 待加入清单 ==='
git add -n predict_p/infer_cfd.py predict_p/scripts predict_p/data/dataset.py 2>&1 | head -20
echo
echo '=== 执行 add（代码 + xlsx，排除 mat/csv/pth/图片）==='
git add predict_p/infer_cfd.py predict_p/data/dataset.py
git add predict_p/scripts -- '*.py' '*.m' 2>/dev/null || git add predict_p/scripts
find predict_p -name '*.xlsx' -not -path '*/output/*' -print0 | xargs -0 -r git add -f
git add -f predict_p/output_cfd/*/predict_p_*/results/test_results.xlsx 2>/dev/null
git add -f predict_p/output_cfd/*/predict_p_*/cfd_predictions.xlsx 2>/dev/null
echo
echo '=== 暂存区文件（前 30 + 总数）==='
git diff --cached --name-status | head -30
echo "staged: $(git diff --cached --name-only | wc -l) 个文件"
echo "staged size: $(git diff --cached --name-only | xargs -r du -ch 2>/dev/null | tail -1)"
echo
echo '=== 确认没混入大文件 ==='
git diff --cached --name-only | grep -E "\.(mat|csv|pth|pt|jpg|png|jpeg)$" || echo '  OK：无 mat/csv/pth/图片'
"""
i, o, e = cli.exec_command(CMD, timeout=600)
print(o.read().decode("utf-8", "replace"))
cli.close()
