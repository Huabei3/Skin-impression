"""下载 3 张原图 + 拼对比图（原图 | 01Preference | 05Youth | 10Ruddy）。"""
import os
import re

import numpy as np
import paramiko
from PIL import Image

HOST, PORT, PWD = "connect.westb.seetacloud.com", 25576, "8X8YapVstn7V"
BASE = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1\beforelossmask_tomax\predict_p_SA"
ORIG_DIR = os.path.join(BASE, "orig")
os.makedirs(ORIG_DIR, exist_ok=True)

stems = ["m08rrs01_01", "m08rrs01_02", "m08rrs01_03"]
cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=25576, username="root", password=PWD, timeout=40)
sftp = cli.open_sftp()
for s in stems:
    sp = s[:3] + s[3]        # m08r -> 场景人
    scene_person = s[:4]
    rp = f"/root/autodl-tmp/rendered_2max/{scene_person}/{s}.jpg"
    lp = os.path.join(ORIG_DIR, f"{s}.jpg")
    sftp.get(rp, lp)
    print("orig", s, os.path.getsize(lp) // 1024, "KB")
sftp.close()
cli.close()

H = 420
rows = []
for s in stems:
    tiles = [("orig", os.path.join(ORIG_DIR, f"{s}.jpg"))]
    for attr in ["01Preference", "05Youth", "10Ruddy"]:
        p = os.path.join(BASE, "pred_pics", f"{s}_{attr}.jpg")
        if os.path.isfile(p):
            tiles.append((attr, p))
    ims = []
    for tag, p in tiles:
        im = Image.open(p).convert("RGB")
        w = int(im.width * H / im.height)
        ims.append(np.asarray(im.resize((w, H), Image.LANCZOS)))
    rows.append(np.concatenate(ims, axis=1))
maxw = max(r.shape[1] for r in rows)
rows = [np.pad(r, ((0, 0), (0, maxw - r.shape[1]), (0, 0)), constant_values=255) for r in rows]
out = os.path.join(BASE, "render_preview.jpg")
Image.fromarray(np.concatenate(rows, axis=0)).save(out, quality=92)
print("saved", out, os.path.getsize(out) // 1024, "KB")
print("每行: 原图 | 01Preference | 05Youth | 10Ruddy")
