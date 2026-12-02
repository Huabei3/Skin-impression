# -*- coding: utf-8 -*-
"""D盘清理扫描工具：找出大目录与可清理的缓存/临时文件"""
import os
import sys
import time

TARGET = 'D:\\'
SKIP_DIRS = {'$RECYCLE.BIN', 'System Volume Information', 'Windows'}

def dir_size(path, skip_hidden=True):
    """递归计算目录大小，跳过常见系统目录"""
    total = 0
    try:
        for root, dirs, files in os.walk(path, topdown=True):
            # 过滤不可访问/系统目录
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('$')]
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

def scan_top(path, top_n=25):
    """扫描一层目录，按大小排序"""
    items = []
    try:
        for name in os.listdir(path):
            p = os.path.join(path, name)
            if os.path.isdir(p):
                s = dir_size(p)
                items.append((p, s))
                print(f'  [{s/2**30:8.2f} GB] {name}', flush=True)
    except OSError:
        pass
    return sorted(items, key=lambda t: -t[1])[:top_n]

def main():
    start = time.time()
    print('=== D盘根目录各文件夹占用 ===', flush=True)
    top = scan_top(TARGET, top_n=30)
    print(f'\n扫描耗时 {time.time()-start:.0f}s')
    print('\n=== 前10大目录 ===')
    for p, s in top[:10]:
        print(f'  {s/2**30:8.2f} GB  {p}')

    print('\n=== 常见可清理项（缓存/临时/垃圾） ===')
    candidates = [
        r'D:\temp',
        r'D:\downloads',
        r'D:\Downloads',
        r'D:\迅雷下载',
        r'D:\BaiduNetdiskDownload',
        r'D:\work\VIVOSkinExpe\deepskin\results',
        r'D:\work\VIVOSkinExpe\deepskin\.git',
        r'D:\work\VIVOSkinExpe\deepskin\__pycache__',
    ]
    for p in candidates:
        if os.path.exists(p):
            s = dir_size(p)
            print(f'  {s/2**30:8.2f} GB  {p}', flush=True)

    print('\n=== D盘各层 __pycache__ / .cache / node_modules 汇总 ===')
    cache_total = 0
    for root, dirs, files in os.walk(TARGET, topdown=True):
        # 只关注缓存类目录
        keep = []
        for d in dirs:
            if d in ('__pycache__', '.cache', 'node_modules', '.ipynb_checkpoints', '.pytest_cache', '.mypy_cache', '.gradle'):
                keep.append(d)
        dirs[:] = keep
        if root.count(os.sep) - TARGET.count(os.sep) > 4:
            dirs[:] = []
            continue
        for d in dirs:
            p = os.path.join(root, d)
            s = dir_size(p)
            cache_total += s
            if s > 50 * 2**20:  # >50MB 才展示
                print(f'  {s/2**30:8.3f} GB  {p}', flush=True)
    print(f'  缓存类目录合计: {cache_total/2**30:.2f} GB')

    print(f'\n总耗时 {time.time()-start:.0f}s')

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
