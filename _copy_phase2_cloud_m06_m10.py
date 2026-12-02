# -*- coding: utf-8 -*-
"""把 phase2_cloud 中已生成好的 m06~m10 (i 组) 渲染图复制到 Android app 的 drawable 目录，
并按 {model}{scene小写}_{frame}.jpg 规则重命名。

源: rendered_python/phase2_cloud/i/{model}/*.jpg  (如 H3K_01[50.05,...].jpg)
目标: D:\work\AndroidStudio\{model}p2/app/src/main/res/drawable/  (如 m06ih3k_01.jpg)
"""
import os
import re
import shutil
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SRC_BASE = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python\rendered_python\phase2_cloud"
DST_BASE = r"D:\work\AndroidStudio"

MODELS = ["m06i", "m07i", "m08i", "m09i", "m10i"]

PAT = re.compile(r"^(.+?)_(\d+)\[.*\]\.jpg$")

def main():
    for model in MODELS:
        src_dir = os.path.join(SRC_BASE, "i", model)
        dst_dir = os.path.join(DST_BASE, model + "p2", "app", "src", "main", "res", "drawable")

        if not os.path.isdir(src_dir):
            print(f"[skip] {model}: 源目录不存在 {src_dir}")
            continue
        if not os.path.isdir(dst_dir):
            print(f"[fail] {model}: 目标 drawable 目录不存在 {dst_dir}")
            continue

        copied = 0
        anomaly = []
        for f in sorted(os.listdir(src_dir)):
            if not f.lower().endswith(".jpg"):
                continue
            m = PAT.match(f)
            if not m:
                anomaly.append(f)
                continue
            scene = m.group(1).lower()
            frame = m.group(2)
            new_name = f"{model}{scene}_{frame}.jpg"
            shutil.copy2(os.path.join(src_dir, f), os.path.join(dst_dir, new_name))
            copied += 1

        status = f"{copied} 张" + (f" | 异常 {len(anomaly)}: {anomaly[:5]}" if anomaly else "")
        print(f"[ok] {model} -> {model}p2 : {status}", flush=True)

    print("=== 完成 ===")

if __name__ == "__main__":
    main()
