"""用 A15 beforelossmask 跑同样的 5 张 CFD：第一轮渲染 + 回灌，与 A13 对比。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=25576, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
PY=/root/miniconda3/envs/deepskin/bin/python
OUT=/root/autodl-tmp/deepskin/predict_p/output
EXP=ablation_lab_vec_v3_beforelossmask
SM=/root/autodl-tmp/a13_smoke/r1_a15
rm -rf $SM

echo '=== A15 round1（5 张，--if_render）==='
$PY -u predict_p/infer_cfd.py \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD --exp-name $EXP \
  --race-ckpt AS --cfd-nations AF,AM \
  --ablation-lab-vec --lab-delta-channels none \
  --if_render --limit 5 --batch-size 4 --num-workers 2 \
  --output-root /root/autodl-tmp/a13_smoke/r1root_a15 \
  --resume $OUT/$EXP/predict_p_AS/checkpoints/best_model.pth 2>&1 | tail -3

echo
echo '=== A15 round2（回灌）==='
$PY -u predict_p/infer_cfd_round2.py \
  --round1-root /root/autodl-tmp/a13_smoke/r1root_a15/$EXP/predict_p_AS \
  --cfd-root /root/autodl-tmp/cfd/Images/CFD \
  --resume $OUT/$EXP/predict_p_AS/checkpoints/best_model.pth \
  --lab-delta-channels none --batch-size 4 2>&1 | tail -14
"""
i, o, e = cli.exec_command(CMD, timeout=2400)
print(o.read().decode("utf-8", "replace"))
cli.close()
