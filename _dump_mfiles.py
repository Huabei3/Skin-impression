# -*- coding: utf-8 -*-
"""Dump 关键 MATLAB 文件内容，便于逐行对照移植"""
import io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

files = [
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\CCT2xyz.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\xyz2uvY.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\uvY2xyz.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\CAT16_D.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\xyz2CCT.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\blackbodySPD.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\uv2xy.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils\xyY2xyz.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\CAT_lab2lab1.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\adjust_dlabs.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\adjust_dlabs_shape1.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\select_type.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\xyz2srgb.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\read_bull.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\get_average.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\xyz2lab.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\lab2xyz2.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\lut3d_xyz2rgbLeo.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\lut3d_rgb2xyz1.m',
    r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\deltaE2000.m',
]

for f in files:
    print('=' * 90)
    print('FILE:', f)
    print('=' * 90)
    try:
        content = open(f, encoding='utf-8', errors='replace').read()
    except Exception as e:
        print('ERR', e)
        continue
    print(content)
    print()
