# -*- coding: utf-8 -*-
"""探察云实例 inst1 环境：cv2/依赖、数据与 LUT 路径、GPU。"""
import paramiko

HOST, PORT, USER, PW = 'connect.westc.seetacloud.com', 54536, 'root', 'HfzVla8XwNaD'

CMDS = [
    'hostname',
    'nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv,noheader',
    'source /root/miniconda3/etc/profile.d/conda.sh 2>/dev/null; conda activate deepskin 2>/dev/null; python -V; python -c "import numpy,pandas,scipy,cv2,openpyxl; print(\"numpy\",numpy.__version__,\"pandas\",pandas.__version__,\"scipy\",scipy.__version__,\"cv2\",cv2.__version__,\"openpyxl\",openpyxl.__version__)" 2>&1',
    'ls /root/autodl-tmp/ 2>&1',
    'ls /root/autodl-tmp/rendered_2max 2>&1 | head -5',
    'ls /root/autodl-tmp/mask 2>&1 | head -5',
    'ls /root/autodl-tmp/render_code/A_characterization/display_model/ 2>&1 | grep -i "datai.*3\\.mat"',
    'ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python 2>&1 | head -10',
    'find /root/autodl-tmp/render_code/I_render_stimuli/rendered_python -maxdepth 3 -type d 2>/dev/null | head -20',
    'du -sh /root/autodl-tmp/rendered_2max /root/autodl-tmp/render_code/I_render_stimuli/rendered_python 2>/dev/null',
]

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, port=PORT, username=USER, password=PW, timeout=25)
for cmd in CMDS:
    print('$ ' + cmd)
    _, out, err = c.exec_command(cmd, timeout=60)
    o = out.read().decode(errors='replace').strip()
    e = err.read().decode(errors='replace').strip()
    print(o if o else ('(no stdout)'))
    if e:
        print('[stderr] ' + e[:500])
    print('---')
c.close()
