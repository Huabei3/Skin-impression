"""校验 CFD 的 test_results.xlsx 结构 + 后台补跑 toMax 缺的 6 个测试。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"

SH = r"""#!/bin/bash
cd /root/autodl-tmp/deepskin || exit 1
PY=/root/miniconda3/envs/deepskin/bin/python
DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
LAB=/root/autodl-tmp/peggy/lab_point_by_name.csv

run() {  # $1=exp $2=race 其余为额外 flag
  exp=$1; race=$2; shift 2
  echo "[$(date '+%H:%M:%S')] START $exp / $race"
  $PY -u predict_p/test_only.py --model-variant v3 \
    --multi-head --attributes all \
    --ablation-lab-center --ablation-loss-type bce_smooth_l1 \
    --ablation-lab-vec --lab-point-csv $LAB \
    "$@" \
    --rgb-backbone simple_cnn --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT --output-root $OUT --num-workers 4 \
    --exp-name $exp --race $race \
    --resume $OUT/$exp/predict_p_$race/checkpoints/best_model.pth 2>&1 | grep -E 'OVERALL|pearson|Error|Traceback|xlsx' | tail -4
  echo "[$(date '+%H:%M:%S')] END   $exp / $race"
}

for R in SA CA AS AF; do
  run ablation_lab_vec_v3 $R
done
for R in AS AF; do
  run ablation_delta_l_only_v3 $R --ablation-delta-lab --lab-delta-channels L --lab-delta-scale 2,8,10
done
echo "[$(date '+%H:%M:%S')] ALL DONE"
"""

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

# 1) CFD 结果结构检查
chk = r"""
/root/miniconda3/envs/deepskin/bin/python - <<'PY'
import pandas as pd
p = "/root/autodl-tmp/deepskin/predict_p/output_cfd/ablation_lab_vec_v3/predict_p_AS/results/test_results.xlsx"
xl = pd.ExcelFile(p)
print("sheets:", len(xl.sheet_names), xl.sheet_names[:6])
o = pd.read_excel(xl, "Overall_01Preference")
print("Overall 行数", len(o), "| pearson_r =", dict(zip(o.iloc[:,0], o.iloc[:,1])).get("pearson_r"))
r = pd.read_excel(xl, "RawData_01Preference")
print("RawData 列:", list(r.columns), "行数", len(r))
print(r.head(2).to_string(index=False))
PY
"""
i, o, e = cli.exec_command(chk, timeout=300)
print("=== CFD test_results.xlsx 结构 ===")
print(o.read().decode("utf-8", "replace"))

# 2) 后台补跑
sftp = cli.open_sftp()
with open(r"C:\Temp\cfd\run_tomax_missing.sh", "w", encoding="utf-8", newline="\n") as fh:
    fh.write(SH)
sftp.put(r"C:\Temp\cfd\run_tomax_missing.sh", "/root/autodl-tmp/run_tomax_missing.sh")
sftp.close()
launch = ("chmod +x /root/autodl-tmp/run_tomax_missing.sh; "
          "nohup bash /root/autodl-tmp/run_tomax_missing.sh > /root/autodl-tmp/tomax_missing.log 2>&1 & echo pid=$!")
i, o, e = cli.exec_command(launch, timeout=60)
print(o.read().decode("utf-8", "replace").strip())
cli.close()
