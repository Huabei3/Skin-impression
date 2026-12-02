# -*- coding: utf-8 -*-
"""查看 XYZcal.m 的逻辑行（排除 CMF 大数据表）"""
content = open(r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\XYZcal.m', encoding='utf-8', errors='replace').read()
lines = content.splitlines()
for i, ln in enumerate(lines):
    s = ln.strip()
    if s and not s.startswith('%') and len(s) < 130:
        print(i + 1, ':', s)
