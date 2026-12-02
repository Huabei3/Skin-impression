"""上传 test_only.py + infer_cfd.py，验证 toMax / CFD 两种 RawData 新列。"""
import hashlib

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
FILES = {
    r"C:\Temp\a13b\test_only.py": "/root/autodl-tmp/deepskin/predict_p/test_only.py",
    r"d:\work\VIVOSkinExpe\deepskin\predict_p\infer_cfd.py":
        "/root/autodl-tmp/deepskin/predict_p/infer_cfd.py",
}
for lp, rp in FILES.items():
    print("md5", hashlib.md5(open(lp, "rb").read()).hexdigest(), lp)

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
for lp, rp in FILES.items():
    sftp.put(lp, rp)
sftp.close()

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
/root/miniconda3/envs/deepskin/bin/python -c "import ast,pathlib;[ast.parse(pathlib.Path(p).read_text(encoding='utf-8')) for p in ['predict_p/test_only.py','predict_p/infer_cfd.py']];print('ast OK')" || exit 1

echo '=== toMax: A13_old / SA 测试（输出到 a13_smoke/out2）==='
OUT2=/root/autodl-tmp/a13_smoke/out2
rm -rf $OUT2
/root/miniconda3/envs/deepskin/bin/python -u predict_p/test_only.py --model-variant v3 \
  --multi-head --attributes all --ablation-lab-center --ablation-loss-type bce_smooth_l1 \
  --ablation-lab-vec --lab-point-csv /root/autodl-tmp/peggy/lab_point_by_name.csv \
  --ablation-delta-lab --lab-delta-channels Lab --lab-delta-scale 2,8,10 \
  --rgb-backbone simple_cnn --global-backbone simple_cnn \
  --data-root /root/autodl-tmp --gt-excel /root/autodl-tmp/gt/toMax_gt.xlsx \
  --output-root $OUT2 --num-workers 4 \
  --exp-name ablation_delta_lab_v3 --race SA \
  --resume /root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_old/predict_p_SA/checkpoints/best_model.pth 2>&1 | tail -3

echo '=== CFD: A15 / SA 族（LF）==='
/root/miniconda3/envs/deepskin/bin/python -u predict_p/infer_cfd.py \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD --exp-name ablation_lab_vec_v3 \
  --race-ckpt SA --cfd-nations LF --ablation-lab-vec \
  --output-root /root/autodl-tmp/a13_smoke/out_cfd --batch-size 8 --num-workers 4 \
  --resume /root/autodl-tmp/deepskin/predict_p/output/ablation_lab_vec_v3_old/predict_p_SA/checkpoints/best_model.pth 2>&1 | tail -3

echo
echo '=== 列检查 ==='
/root/miniconda3/envs/deepskin/bin/python - <<'PY'
import pandas as pd
p1 = "/root/autodl-tmp/a13_smoke/out2/ablation_delta_lab_v3/predict_p_SA/results/test_results.xlsx"
d1 = pd.read_excel(p1, sheet_name="RawData_01Preference")
print("toMax 列:", list(d1.columns))
print(d1.head(3).to_string(index=False))
p2 = "/root/autodl-tmp/a13_smoke/out_cfd/ablation_lab_vec_v3/predict_p_SA/results/test_results.xlsx"
d2 = pd.read_excel(p2, sheet_name="RawData_01Preference")
print("\nCFD 列:", list(d2.columns))
print(d2.head(3).to_string(index=False))
PY
"""
i, o, e = cli.exec_command(CMD, timeout=2400)
print(o.read().decode("utf-8", "replace"))
cli.close()
