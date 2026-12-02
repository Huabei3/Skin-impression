"""③ 云端 output 下 A13~A15 改名 _old；并探测 dataset 签名/属性GT/mask 取值。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)

CMD = r"""
cd /root/autodl-tmp/deepskin || exit 1
echo '=== ③ 改名前 ==='
ls -d predict_p/output/ablation_{delta_lab,delta_l_only,lab_vec}_v3 2>/dev/null
for E in ablation_delta_lab_v3 ablation_delta_l_only_v3 ablation_lab_vec_v3; do
  if [ -d "predict_p/output/$E" ] && [ ! -d "predict_p/output/${E}_old" ]; then
    mv "predict_p/output/$E" "predict_p/output/${E}_old" && echo "  renamed $E -> ${E}_old"
  elif [ -d "predict_p/output/${E}_old" ]; then
    echo "  skip $E (${E}_old 已存在)"
  fi
done
echo '=== 改名后 ==='
ls -d predict_p/output/*_old 2>/dev/null
echo
echo '=== dataset 类签名 ==='
sed -n '26,50p' predict_p/data/dataset.py
echo
echo '=== create_data_loaders 里是否传 attribute_gt_dir ==='
grep -n "attribute_gt_dir\|ATTRIBUTE_GT_DIR\|attribute_scores" predict_p/data/dataset.py predict_p/trainer.py predict_p/train.py | head -12
echo
echo '=== 每属性 GT 文件 ==='
ls /root/autodl-tmp/gt/toMax_gt_*.xlsx | head -12
"""
i, o, e = cli.exec_command(CMD, timeout=600)
print(o.read().decode("utf-8", "replace"))

# mask 取值
CODE = r'''
import numpy as np
from PIL import Image
p = "/root/autodl-tmp/cfd/Images/CFD/AF-200/CFD-AF-200-228-N-mask.png"
m = Image.open(p)
a = np.array(m)
print("mask:", m.mode, a.shape, "dtype", a.dtype, "values:", np.unique(a)[:6], "唯一值数", len(np.unique(a)))
if a.ndim == 3:
    print("  通道数", a.shape[2], "| 通道0 唯一值", np.unique(a[..., 0])[:6])
print("  ==1 像素数:", int((a == 1).sum()), "| >0 像素数:", int((a > 0).sum()), "| 总像素:", a.size)
'''
sftp = cli.open_sftp()
with open(r"C:\Temp\cfd\_mask.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\cfd\_mask.py", "/root/autodl-tmp/_mask.py")
sftp.close()
print("=== mask 取值 ===")
i, o, e = cli.exec_command(
    "cd /root/autodl-tmp/deepskin && /root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_mask.py",
    timeout=180)
print(o.read().decode("utf-8", "replace"))
cli.close()
