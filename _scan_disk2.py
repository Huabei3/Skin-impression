# -*- coding: utf-8 -*-
"""二级深度扫描：已知大目录的内部构成"""
import os
import sys
import json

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
    """扫描一级子目录"""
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

report = {}

targets = {
    'VIVOSkinExpe': r'D:\work\VIVOSkinExpe',
    'secondYearMaster': r'D:\work\secondYearMaster',
    'apply': r'D:\work\secondYearMaster\apply',
    'results': r'D:\work\VIVOSkinExpe\deepskin\results',
    'v3new1': r'D:\work\VIVOSkinExpe\deepskin\results\v3new1',
}

for label, path in targets.items():
    print(f'\n===== {label} ({path}) =====', flush=True)
    report[label] = scan_level(path)
    for name, s in report[label]:
        print(f'  {s/2**30:8.2f} GB  {name}', flush=True)

# TOFEL 内部（中文路径）
print('\n===== TOFEL内部 =====', flush=True)
tofel = r'D:\work\secondYearMaster\apply\TOFEL\托福资料'
items = scan_level(tofel, 25)
report['TOFEL'] = items
for name, s in items:
    print(f'  {s/2**30:8.2f} GB  {name}', flush=True)

with open(r'D:\work\VIVOSkinExpe\deepskin\_scan_report.json', 'w', encoding='utf-8') as f:
    json.dump(report, f, ensure_ascii=False, indent=1, default=lambda o: (o, o[1]/2**30 if isinstance(o, tuple) else o))
print('\n报告已保存到 _scan_report.json')
