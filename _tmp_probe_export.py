"""查看 test_only.export_to_xlsx 的签名与依赖，以及现有 test_results.xlsx 的 sheet 结构。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

cmd = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== export_to_xlsx 定义 ==='
grep -n "def export_to_xlsx" -A 12 predict_p/test_only.py
echo
echo '=== 它用到 args 的地方 ==='
sed -n '/def export_to_xlsx/,/^def /p' predict_p/test_only.py | grep -n "args\." | head -10
echo
echo '=== 现有 toMax 结果表的 sheet 列表（A13 CA 前 8 个 + 总数） ==='
/root/miniconda3/envs/deepskin/bin/python - <<'PY'
import pandas as pd
p = "/root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3/predict_p_CA/results/test_results.xlsx"
xl = pd.ExcelFile(p)
print("sheets:", len(xl.sheet_names))
print(xl.sheet_names[:8])
df = pd.read_excel(xl, "Overall_01Preference")
print("Overall 列:", list(df.columns), "行数:", len(df))
print(df.head(4).to_string(index=False))
d2 = pd.read_excel(xl, "RawData_01Preference")
print("RawData 列:", list(d2.columns), "行数:", len(d2))
print(d2.head(2).to_string(index=False))
PY
"""
stdin, stdout, stderr = cli.exec_command(cmd, timeout=300)
print(stdout.read().decode("utf-8", "replace"))
cli.close()
