"""确认 GT 文件结构（单文件 vs 每属性）+ 尝试推送 GitHub。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

GTPROBE = r"""
cd /root/autodl-tmp/deepskin || exit 1
/root/miniconda3/envs/deepskin/bin/python - <<'PY'
import pandas as pd
for p in ["/root/autodl-tmp/gt/toMax_gt.xlsx",
          "/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx",
          "/root/autodl-tmp/gt/toMax_gt_05Youth.xlsx"]:
    try:
        xl = pd.ExcelFile(p)
    except Exception as e:
        print(p, "ERR", e); continue
    print("=" * 70)
    print(p, "| sheets:", len(xl.sheet_names), xl.sheet_names[:3])
    d = pd.read_excel(xl, sheet_name=xl.sheet_names[0])
    print("  columns:", list(d.columns))
    print(d.head(2).to_string(index=False))
PY
"""

PUSH = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== gitignore 关键项 ==='
cat .gitignore 2>/dev/null | head -20
echo
echo '=== 将要提交的规模（只统计代码/xlsx）==='
git status --porcelain | head -20
echo "untracked size: $(git status --porcelain | wc -l) 条"
echo
echo '=== 尝试推送 ==='
GIT_TERMINAL_PROMPT=0 timeout 180 git push -u origin HEAD:deepskin 2>&1 | tail -8
echo "push rc=$?"
"""

for name, cmd in [("GT 结构", GTPROBE), ("git push", PUSH)]:
    print(f"\n########## {name} ##########")
    i, o, e = cli.exec_command(cmd, timeout=600)
    print(o.read().decode("utf-8", "replace"))
cli.close()
