# -*- coding: utf-8 -*-
"""检查 D:/work/AndroidStudio 顶层工程目录，定位 MATLAB app_test 的 p2 数据。"""
import os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

root = r"D:\work\AndroidStudio"
print("AndroidStudio 存在:", os.path.isdir(root))
if not os.path.isdir(root):
    sys.exit()

top = sorted(os.listdir(root))
print("顶层项数:", len(top))
for t in top:
    print("  ", t)

# 找 model 工程 (f01i 等)
models = [t for t in top if len(t) == 4 and t[0] in "fm" and t[1:3].isdigit() and t[3] in "ir"]
print("\nmodel 工程:", models)

if models:
    m = models[0]
    d = os.path.join(root, m, "app", "src", "main", "res", "drawable")
    print(f"\n=== {m}/app/src/main/res/drawable ===")
    if os.path.isdir(d):
        fs = sorted(os.listdir(d))
        print("文件数:", len(fs))
        print("前10:", fs[:10])
    else:
        print("不存在! 尝试其他路径...")
        # 递归找 drawable
        for cur, dirs, files in os.walk(os.path.join(root, m)):
            if "drawable" in cur and files:
                print("发现:", cur, "| 文件数:", len(files), "| 前5:", sorted(files)[:5])
                break
