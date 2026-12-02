# -*- coding: utf-8 -*-
"""确认 AndroidStudio drawable 与 I_render_stimuli/rendered 结构。"""
import os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# 1. AndroidStudio drawable
for model in ["f01i", "f01r", "m01i"]:
    d = rf"D:\work\AndroidStudio\Primaries\app\src\main\res\drawable\{model}"
    print(f"[drawable {model}]", "存在" if os.path.isdir(d) else "不存在")
    if os.path.isdir(d):
        fs = sorted(os.listdir(d))
        print("  jpg:", sum(1 for f in fs if f.lower().endswith(".jpg")), "| 前5:", fs[:5])
# res 目录本身
res = r"D:\work\AndroidStudio\Primaries\app\src\main\res"
print("[res]", os.listdir(res) if os.path.isdir(res) else "不存在")

# 2. I_render_stimuli/rendered 结构
root = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered"
print("\n=== rendered 结构 ===")
if os.path.isdir(root):
    for cur, dirs, files in os.walk(root):
        depth = cur[len(root):].count(os.sep)
        if depth > 3:
            dirs[:] = []
            continue
        rel = cur[len(root):] or "\\"
        n_jpg = sum(1 for f in files if f.lower().endswith(".jpg"))
        print("  " * depth + f"+ {rel}  jpg={n_jpg}")
        if depth == 3 and files:
            for f in sorted(files)[:5]:
                print("  " * 4 + f"- {f}")
else:
    print("  不存在")

# 3. toMax/rendered_2max 确认 phase1
p1 = r"D:\work\VIVOSkinExpe\toMax\rendered_2max"
print("\n=== phase1 rendered_2max ===")
print("[OK]" if os.path.isdir(p1) else "[MISS]")
if os.path.isdir(p1):
    models = sorted(os.listdir(p1))
    print("  model 数:", len(models), "| 前5:", models[:5])
    d = os.path.join(p1, "f01i")
    if os.path.isdir(d):
        fs = sorted(os.listdir(d))
        print("  f01i jpg:", sum(1 for f in fs if f.lower().endswith(".jpg")), "| 前5:", [f for f in fs if f.lower().endswith(".jpg")][:5])
