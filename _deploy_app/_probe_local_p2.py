# -*- coding: utf-8 -*-
"""探查本地 p2 数据源: rendered_python / rendered / AndroidStudio。"""
import os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

def show_tree(root, max_depth=3, max_files=8):
    if not os.path.isdir(root):
        print(f"[MISS] {root}")
        return
    print(f"[OK] {root}")
    for cur, dirs, files in os.walk(root):
        depth = cur[len(root):].count(os.sep)
        if depth > max_depth:
            dirs[:] = []
            continue
        rel = cur[len(root):] or "\\"
        n_jpg = sum(1 for f in files if f.lower().endswith(".jpg"))
        sz = sum(os.path.getsize(os.path.join(cur, f)) for f in files) / 1e6
        print("  " * depth + f"+ {rel}  jpg={n_jpg}  size={sz:.1f}MB")
        if depth == max_depth and files:
            for f in sorted(files)[:max_files]:
                fp = os.path.join(cur, f)
                print("  " * (depth + 1) + f"- {f}  ({os.path.getsize(fp)}B)")
            if len(files) > max_files:
                print("  " * (depth + 1) + f"... ({len(files)-max_files} more)")

print("=" * 70)
show_tree(r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python\rendered_python", max_depth=3)
print()
show_tree(r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered", max_depth=2)
print()
print("AndroidStudio:", "存在" if os.path.isdir(r"D:\work\AndroidStudio") else "不存在")
if os.path.isdir(r"D:\work\AndroidStudio"):
    show_tree(r"D:\work\AndroidStudio", max_depth=4)
