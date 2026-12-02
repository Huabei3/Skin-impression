# -*- coding: utf-8 -*-
"""一次性脚本：提取 10° CMF 数据
1) XYZcal.m case 10 的 360:1:830 表   -> cie_cmf_10deg.npy
2) selectcmf.m 的 cmf10 (380:5:780)   -> cie_cmf10_selectcmf.npy
"""
import numpy as np
import re
import os

utils = r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\utils'
outdir = r'D:\work\VIVOSkinExpe\deepskin\I_render_stimuli_python\data'
os.makedirs(outdir, exist_ok=True)


def parse_obs_block(src_file, case_start, case_end, n_rows, n_cols=4):
    content = open(src_file, encoding='utf-8', errors='replace').read()
    start = content.index(case_start)
    end = content.index(case_end)
    block = content[start:end]
    i = block.index('obs=[')
    j = block.index(';', i)
    data_str = block[i + 5:j]
    toks = [t for t in re.split(r"[\t \r\n\'\"\;,\[\]()]+", data_str) if t != '']
    vals = np.array([float(t) for t in toks])
    print(f'{case_start}: n tokens = {vals.size}, expect {n_rows * n_cols}')
    arr = vals.reshape(n_rows, n_cols, order='F')
    return arr


# 1) XYZcal case 10
cmf10 = parse_obs_block(
    os.path.join(utils, 'XYZcal.m'), 'case 10', 'case 20062', 471)
print('cmf10 col0:', cmf10[:3, 0], '...', cmf10[-3:, 0])
print('cmf10 y max @', int(cmf10[np.argmax(cmf10[:, 2]), 0]), 'nm, val',
      cmf10[np.argmax(cmf10[:, 2]), 2])
np.save(os.path.join(outdir, 'cie_cmf_10deg.npy'), cmf10)
print('saved cie_cmf_10deg.npy')

# 2) selectcmf 的 cmf10
content = open(os.path.join(utils, 'selectcmf.m'), encoding='utf-8',
               errors='replace').read()
i = content.index('cmf10=')
j = content.index(';', i)
data_str = content[i + 6:j]
toks = [t for t in re.split(r"[\t \r\n\'\"\;,\[\]()]+", data_str) if t != '']
vals = np.array([float(t) for t in toks])
n = vals.size
print('cmf10 tokens:', n)
# 实测 1884 token = 471x4（波长 360:1:830）
n_rows = 471
assert n == n_rows * 4, f'unexpected size {n}'
arr = vals.reshape(n_rows, 4, order='F')
print('cmf10 col0:', arr[:3, 0], '...', arr[-3:, 0])
print('cmf10 y max @', int(arr[np.argmax(arr[:, 2]), 0]), 'nm, val',
      arr[np.argmax(arr[:, 2]), 2])
np.save(os.path.join(outdir, 'cie_cmf10_selectcmf.npy'), arr)
print('saved cie_cmf10_selectcmf.npy')
