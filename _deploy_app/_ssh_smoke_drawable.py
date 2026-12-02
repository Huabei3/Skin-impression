# -*- coding: utf-8 -*-
"""云上冒烟 v2: drawable 结构 A, --subs f01i --limit 2 --dbg-first。"""
import paramiko, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)

cmd = (
    "cd /root/autodl-tmp/render_code/I_render_stimuli_python && "
    "source /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin && "
    "python compare_phase12_app.py "
    "--p1-root /root/autodl-tmp/rendered_2max "
    "--p2-root /root/autodl-tmp/android_drawable "
    "--mask-root /root/autodl-tmp/mask "
    "--lut1 /root/autodl-tmp/render_code/A_characterization/display_model/datai_ipv35_3.mat "
    "--lut2 /root/autodl-tmp/render_code/A_characterization/display_model/datai_ipv30_phase2_3.mat "
    "--out /root/autodl-tmp/render_code/I_render_stimuli_python/_tmp_out/compare_phase12_app_smoke_drawable.xlsx "
    "--subs f01i --limit 2 --dbg-first"
)
print("=== [cmd] " + cmd.split("&& ")[-1][:130] + " ... ===", flush=True)
stdin, stdout, stderr = ssh.exec_command(cmd, timeout=1200)
out = stdout.read().decode("utf-8", "replace")
err = stderr.read().decode("utf-8", "replace")
print("=== STDOUT (tail) ===")
print(out[-6000:] if len(out) > 6000 else out)
if err.strip():
    print("=== STDERR ===")
    print(err[-3000:])
ssh.close()
