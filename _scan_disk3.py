# -*- coding: utf-8 -*-
"""三级扫描：TOFEL内部/其他大目录构成 + checkpoint统计"""
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')

def dir_size(path):
    total = 0
    try:
        for root, dirs, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    if os.path.exists(fp):
                        total += os.path.getsize(fp)
                except (OSError, PermissionError):
                    pass
    except (OSError, PermissionError):
        pass
    return total

def scan_level(base, top_n=20):
    items = []
    try:
        for name in os.listdir(base):
            p = os.path.join(base, name)
            if os.path.isdir(p):
                items.append((name, dir_size(p)))
    except OSError as e:
        print(f'  [错误] {base}: {e}')
    items.sort(key=lambda t: -t[1])
    return items[:top_n]

def ext_stats(base):
    """按扩展名统计文件大小"""
    from collections import defaultdict
    agg = defaultdict(lambda: [0, 0])
    for root, dirs, files in os.walk(base):
        for f in files:
            fp = os.path.join(root, f)
            try:
                if os.path.exists(fp):
                    ext = os.path.splitext(f)[1].lower() or '(无)'
                    agg[ext][0] += 1
                    agg[ext][1] += os.path.getsize(fp)
            except (OSError, PermissionError):
                pass
    for ext, (cnt, sz) in sorted(agg.items(), key=lambda kv: -kv[1][1])[:12]:
        print(f'    {ext:10s} {cnt:6d} 个  {sz/2**30:8.2f} GB')

print('===== 托福 内部 =====')
scan_base = r'D:\work\secondYearMaster\apply\TOFEL\托福资料\托福'
for name, s in scan_level(scan_base, 25):
    print(f'  {s/2**30:8.2f} GB  {name}')
print('  托福目录文件构成:')
ext_stats(scan_base)

print('\n===== 托福网课 内部 =====')
scan_base2 = r'D:\work\secondYearMaster\apply\TOFEL\托福资料\托福网课'
for name, s in scan_level(scan_base2, 25):
    print(f'  {s/2**30:8.2f} GB  {name}')
print('  托福网课文件构成:')
ext_stats(scan_base2)

print('\n===== original_image_XYZ 内部 =====')
for name, s in scan_level(r'D:\work\VIVOSkinExpe\original_image_XYZ', 25):
    print(f'  {s/2**30:8.2f} GB  {name}')

print('\n===== toMax 内部 =====')
for name, s in scan_level(r'D:\work\VIVOSkinExpe\toMax', 15):
    print(f'  {s/2**30:8.2f} GB  {name}')
print('  toMax文件构成:')
ext_stats(r'D:\work\VIVOSkinExpe\toMax')

print('\n===== PeggySkinBackup 内部 =====')
for name, s in scan_level(r'D:\work\VIVOSkinExpe\PeggySkinBackup', 15):
    print(f'  {s/2**30:8.2f} GB  {name}')

print('\n===== thesis 内部 =====')
for name, s in scan_level(r'D:\work\VIVOSkinExpe\thesis', 15):
    print(f'  {s/2**30:8.2f} GB  {name}')

print('\n===== 胶囊小兔 (work) =====')
for name, s in scan_level(r'D:\work\胶囊小兔', 15):
    print(f'  {s/2**30:8.2f} GB  {name}')
print('  胶囊小兔文件构成:')
ext_stats(r'D:\work\胶囊小兔')

print('\n===== HDR (work) =====')
for name, s in scan_level(r'D:\work\HDR', 15):
    print(f'  {s/2**30:8.2f} GB  {name}')

print('\n===== results/v3new1 checkpoint统计 =====')
pth_total = 0
pth_cnt = 0
xlsx_total = 0
for root, dirs, files in os.walk(r'D:\work\VIVOSkinExpe\deepskin\results\v3new1'):
    for f in files:
        fp = os.path.join(root, f)
        try:
            sz = os.path.getsize(fp)
            if f.endswith('.pth'):
                pth_total += sz
                pth_cnt += 1
            elif f.endswith('.xlsx'):
                xlsx_total += sz
        except OSError:
            pass
print(f'  .pth 文件: {pth_cnt} 个, 共 {pth_total/2**30:.2f} GB')
print(f'  .xlsx 文件: 共 {xlsx_total/2**30:.2f} GB')

# 列出最大的pth文件（前20）
all_pth = []
for root, dirs, files in os.walk(r'D:\work\VIVOSkinExpe\deepskin\results\v3new1'):
    for f in files:
        if f.endswith('.pth'):
            fp = os.path.join(root, f)
            try:
                all_pth.append((fp, os.path.getsize(fp)))
            except OSError:
                pass
all_pth.sort(key=lambda t: -t[1])
print('  最大的 .pth 文件:')
for fp, sz in all_pth[:20]:
    print(f'    {sz/2**30:7.3f} GB  {fp}')
