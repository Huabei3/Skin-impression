"""上传两文件，验证 batch 里各属性 lab/score 是否不同，并取回 diff。"""
import hashlib

import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
FILES = {
    r"C:\Temp\a13b\dataset.py": "/root/autodl-tmp/deepskin/predict_p/data/dataset.py",
    r"C:\Temp\a13b\trainer.py": "/root/autodl-tmp/deepskin/predict_p/trainer.py",
}
for lp, rp in FILES.items():
    print("md5", lp, hashlib.md5(open(lp, "rb").read()).hexdigest())

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
for lp, rp in FILES.items():
    sftp.put(lp, rp)
sftp.close()

CHECK = r'''
import sys
sys.path.insert(0, "/root/autodl-tmp/deepskin")
from pathlib import Path
import torch
from predict_p.config import Config
from predict_p.data.dataset import create_data_loaders
from predict_p.test_only import ALL_ATTRIBUTES, _apply_model_variant_overrides, _apply_race_overrides

D = Path("/root/autodl-tmp")
cfg = Config.get_config_dict()
cfg.update({
    "FACE_RGB_ROOT": str(D / "rendered_face"),
    "FACE_UV_ROOT": str(D / "rendered_face_uv"),
    "GLOBAL_RGB_ROOT": str(D / "rendered_2max"),
    "GT_EXCEL_PATH": str(D / "gt" / "toMax_gt.xlsx"),
    "ATTRIBUTE_GT_DIR": str(D / "gt"),
    "MODEL_VARIANT": "v3", "MULTI_HEAD": True,
    "ATTRIBUTE_HEAD_NAMES": list(ALL_ATTRIBUTES),
    "ABLATION_LAB_CENTER": True, "ABLATION_LAB_VEC": True,
    "LAB_POINT_CSV": str(D / "peggy" / "lab_point_by_name.csv"),
    "LAB_DELTA_CHANNELS": "Lab", "LAB_DELTA_SCALE": "2,8,10",
})
cfg.setdefault("DATALOADER", {})["num_workers"] = 0
_apply_model_variant_overrides(cfg); _apply_race_overrides(cfg, "CA")
tr, va, te = create_data_loaders(cfg)
b = next(iter(tr))
print("batch keys:", sorted(b.keys()))
print("attribute_scores:", tuple(b["attribute_scores"].shape), b["attribute_scores"][0].numpy().round(3))
print("attribute_lab   :", tuple(b["attribute_lab"].shape))
lab = b["attribute_lab"][0].view(-1, 3)
print("  第 1 个样本的各属性 lab_center:")
for i, a in enumerate(ALL_ATTRIBUTES):
    print(f"    {a:18s} L={lab[i,0]:.3f} a={lab[i,1]:.3f} b={lab[i,2]:.3f}")
n_nan = int(torch.isnan(b["attribute_lab"]).sum())
print("attribute_lab NaN 数:", n_nan, "/", b["attribute_lab"].numel())
'''

sftp = cli.open_sftp()
with open(r"C:\Temp\a13b\_chk.py", "w", encoding="utf-8") as fh:
    fh.write(CHECK)
sftp.put(r"C:\Temp\a13b\_chk.py", "/root/autodl-tmp/_chk_attr.py")
sftp.close()

cmd = ("cd /root/autodl-tmp/deepskin && "
       "/root/miniconda3/envs/deepskin/bin/python -c \"import ast,pathlib;[ast.parse(pathlib.Path(p).read_text(encoding='utf-8')) for p in ['predict_p/data/dataset.py','predict_p/trainer.py']];print('ast OK')\" && "
       "/root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_chk_attr.py 2>&1 | tail -22 && "
       "git --no-pager diff -U3 -- predict_p/data/dataset.py predict_p/trainer.py > /root/autodl-tmp/diff_attr.txt; wc -l /root/autodl-tmp/diff_attr.txt")
i, o, e = cli.exec_command(cmd, timeout=900)
print(o.read().decode("utf-8", "replace"))

sftp = cli.open_sftp()
sftp.get("/root/autodl-tmp/diff_attr.txt", r"C:\Temp\a13b\diff_attr.txt")
sftp.close()
cli.close()
print("diff saved")
