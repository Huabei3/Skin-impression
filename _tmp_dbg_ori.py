"""调试 CFD ori_Lab 计算：打印 mask / lab 的形状与均值。"""
import paramiko

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"

CODE = r'''
import sys
sys.path.insert(0, "/root/autodl-tmp/deepskin")
import numpy as np
from pathlib import Path
from PIL import Image
from predict_p.infer_cfd import srgb_to_lab, mean_lab_masked, mean_lab_of

d = Path("/root/autodl-tmp/cfd/Images/CFD/LF-200")
stem = "CFD-LF-200-058-N"
orig = next(p for p in d.iterdir() if p.stem == stem and p.suffix == ".jpg")
mask = next(p for p in d.iterdir() if p.stem == stem + "-mask")
print("orig:", orig.name, Image.open(orig).size, "| mask:", mask.name, Image.open(mask).size)

img = Image.open(orig).convert("RGB")
rgb = np.asarray(img)
print("rgb shape", rgb.shape, "| mean rgb", rgb.reshape(-1, 3).mean(axis=0).round(2))

lab = srgb_to_lab(rgb)
print("lab shape", lab.shape, "| lab mean(all)", lab.reshape(-1, 3).mean(axis=0).round(3))
print("lab L range", lab[..., 0].min().round(2), lab[..., 0].max().round(2))

m = np.asarray(Image.open(mask).convert("L"))
print("mask shape", m.shape, "unique", np.unique(m)[:5], "| >0 比例", round((m > 0).mean(), 4))

sel = m > 0
print("sel shape", sel.shape, "sum", int(sel.sum()))
sub = lab[sel]
print("sub shape", sub.shape, "sub mean", sub.mean(axis=0).round(4))

print("\nmean_lab_masked ->", mean_lab_masked(img, mask))
print("mean_lab_of(face) ->", mean_lab_of(Image.open(next(p for p in d.iterdir() if p.stem == stem + '-face'))))
'''

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
with open(r"C:\Temp\a13b\_dbgori.py", "w", encoding="utf-8") as fh:
    fh.write(CODE)
sftp.put(r"C:\Temp\a13b\_dbgori.py", "/root/autodl-tmp/_dbgori.py")
sftp.close()
i, o, e = cli.exec_command(
    "cd /root/autodl-tmp/deepskin && /root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/_dbgori.py 2>&1 | tail -20",
    timeout=300)
print(o.read().decode("utf-8", "replace"))
cli.close()
