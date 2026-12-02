# -*- coding: utf-8 -*-
"""一次性脚本：从 XYZcal.m 提取 CIE 1931 2° CMF 数据，保存为 npy 供 Python 项目使用"""
import numpy as np
import re
import os

src = r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\utils\XYZcal.m'
content = open(src, encoding='utf-8', errors='replace').read()

start = content.index('case 2')
end = content.index('case 10')
block = content[start:end]
i = block.index('obs=[')
j = block.index(';', i)
data_str = block[i + 5:j]

toks = [t for t in re.split(r"[\t \r\n\'\"\;,\[\]()]+", data_str) if t != '']
vals = np.array([float(t) for t in toks])
print('n tokens:', vals.size)

# MATLAB 中 obs=[...] 是 4 列（波长,x,y,z），列优先存 471 行 x 4 列
arr = vals.reshape(471, 4, order='F')
print('F-order shape', arr.shape)
print('col0 (wavelength):', arr[:5, 0], '...', arr[-3:, 0])
print('row0 (360nm):', arr[0])
print('row300 (660nm):', arr[300])
print('row470 (830nm):', arr[470])
print('x max at', 360 + int(np.argmax(arr[:, 1])), 'val', arr[np.argmax(arr[:, 1]), 1])
print('y max at', 360 + int(np.argmax(arr[:, 2])), 'val', arr[np.argmax(arr[:, 2]), 2])
print('z max at', 360 + int(np.argmax(arr[:, 3])), 'val', arr[np.argmax(arr[:, 3]), 3])

outdir = r'D:\work\VIVOSkinExpe\deepskin\I_render_stimuli_python\data'
os.makedirs(outdir, exist_ok=True)
np.save(os.path.join(outdir, 'cie_cmf_2deg.npy'), arr)
print('saved OK')
