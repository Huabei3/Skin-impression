# -*- coding: utf-8 -*-
"""检查 rendered_2max(phase1) 与 rendered_python(phase2) 的文件覆盖度。"""
import paramiko

HOST, PORT, USER, PW = 'connect.westc.seetacloud.com', 54536, 'root', 'HfzVla8XwNaD'

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, port=PORT, username=USER, password=PW, timeout=25)

CMDS = [
    # phase1 覆盖
    'ls /root/autodl-tmp/rendered_2max | wc -l',
    'find /root/autodl-tmp/rendered_2max -maxdepth 2 -type f -name "*.jpg" | wc -l',
    # phase2 rendered_python 覆盖
    'find /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/phase2/i -type f -name "*.jpg" | wc -l',
    'ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/rs | wc -l',
    'find /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/rs -type f -name "*.jpg" | wc -l',
    # phase2 每个 model 的文件数（phase2/i）
    'for d in /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/phase2/i/*/; do echo "$(basename $d) $(find $d -type f -name "*.jpg" | wc -l)"; done | head -45',
    # 命名样例
    'ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/phase2/i/f01i | head -8',
    'ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/rs/f01r | head -8',
    # phase1 命名样例
    'ls /root/autodl-tmp/rendered_2max/f01i | head -8',
    'ls /root/autodl-tmp/rendered_2max/f01r | head -8',
    # 有 [Lab] 后缀的文件占比
    'find /root/autodl-tmp/render_code/I_render_stimuli/rendered_python -type f -name "*.jpg" | grep -c "\\[Lab\\]" || true',
    'find /root/autodl-tmp/render_code/I_render_stimuli/rendered_python -type f -name "*.jpg" | wc -l',
]

for cmd in CMDS:
    print('$ ' + cmd)
    _, out, err = c.exec_command(cmd, timeout=90)
    o = out.read().decode(errors='replace').strip()
    e = err.read().decode(errors='replace').strip()
    print(o if o else '(no stdout)')
    if e:
        print('[stderr] ' + e[:300])
    print('---')
c.close()
