"""把 toMax 渲染图与原图拼成对比图，便于查看差别。"""
import glob
import os

import numpy as np
from PIL import Image

BASE = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\beforelossmask_tomax\predict_p_SA"
GLOBAL_ROOT = r"\\"  # 云端路径不可用，改用 check_pics 对照
OUT = os.path.join(BASE, "render_preview.jpg")

pics = sorted(glob.glob(os.path.join(BASE, "pred_pics", "*.jpg")))
print("pred_pics:", len(pics))
# 取第一张图（按 original_name）的三个属性
if not pics:
    raise SystemExit("没有 pred_pics")
stem = os.path.basename(pics[0]).split("_")[0]
sel = []
for attr in ["01Preference", "05Youth", "10Ruddy"]:
    p = os.path.join(BASE, "pred_pics", f"{stem}_{attr}.jpg")
    if os.path.isfile(p):
        sel.append((attr, p))
chk = os.path.join(BASE, "check_pics", f"{stem}.jpg")
if os.path.isfile(chk):
    sel.insert(0, ("mask", chk))

H = 420
ims = []
for tag, p in sel:
    im = Image.open(p).convert("RGB")
    w = int(im.width * H / im.height)
    ims.append(np.asarray(im.resize((w, H), Image.LANCZOS)))
Image.fromarray(np.concatenate(ims, axis=1)).save(OUT, quality=92)
print("saved", OUT, "|", " | ".join(t for t, _ in sel))
