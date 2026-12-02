# -*- coding: utf-8 -*-
"""最终确认：zip内容 / checkpoint构成 / 重复目录"""
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')

# 1. toMax 里的 zip
print('===== toMax zip 文件 =====')
toMax = r'D:\work\VIVOSkinExpe\toMax'
for root, dirs, files in os.walk(toMax):
    for f in files:
        if f.lower().endswith('.zip'):
            fp = os.path.join(root, f)
            print(f'  {os.path.getsize(fp)/2**30:.2f} GB  {fp}')

# 2. v3new1 各实验目录的 checkpoint 构成
print('\n===== v3new1 各实验 checkpoint 构成 =====')
base = r'D:\work\VIVOSkinExpe\deepskin\results\v3new1'
for exp in sorted(os.listdir(base)):
    exp_path = os.path.join(base, exp)
    if not os.path.isdir(exp_path):
        continue
    ckpt_dir = os.path.join(exp_path, 'predict_p')
    if not os.path.isdir(ckpt_dir):
        ckpt_dir = exp_path
    # 找所有 checkpoints 目录下的 pth
    n_epoch = 0
    n_best = 0
    sz = 0
    for root, dirs, files in os.walk(exp_path):
        for f in files:
            if f.endswith('.pth'):
                fp = os.path.join(root, f)
                sz += os.path.getsize(fp)
                if f.startswith('checkpoint_epoch'):
                    n_epoch += 1
                elif f.startswith('best_model'):
                    n_best += 1
    print(f'  {exp:35s} epoch={n_epoch:3d} best={n_best}  共{sz/2**30:.2f}GB')

# 3. TOFEL 写作类重复检查
print('\n===== TOFEL 写作类 重复检查 =====')
w1 = r'D:\work\secondYearMaster\apply\TOFEL\托福资料\托福\托福写作类'
w2 = r'D:\work\secondYearMaster\apply\TOFEL\托福资料\托福\托福写作类(1)'
def file_map(path):
    m = {}
    for root, dirs, files in os.walk(path):
        for f in files:
            fp = os.path.join(root, f)
            try:
                m[f] = m.get(f, 0) + os.path.getsize(fp)
            except OSError:
                pass
    return m
m1, m2 = file_map(w1), file_map(w2)
same = set(m1) & set(m2)
only2 = set(m2) - set(m1)
print(f'  同名文件(可删重复): {len(same)} 个, 共 {sum(m2[k] for k in same)/2**30:.2f} GB')
print(f'  仅(1)中独有: {len(only2)} 个, 共 {sum(m2[k] for k in only2)/2**30:.2f} GB')
