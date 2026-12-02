# -*- coding: utf-8 -*-
"""inst1 冒烟: 云上跑 compare_phase12_app.py --limit 2 --dbg-first。"""
import paramiko

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

def run(ssh, cmd, timeout=1800):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    return out, err

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)

    mkdir, _ = run(ssh, "mkdir -p /root/autodl-tmp/render_code/I_render_stimuli_python/_tmp_out")

    cmd = (
        "cd /root/autodl-tmp/render_code/I_render_stimuli_python && "
        "source /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin && "
        "python compare_phase12_app.py "
        "--p1-root /root/autodl-tmp/rendered_2max "
        "--p2-root /root/autodl-tmp/render_code/I_render_stimuli/rendered_python "
        "--mask-root /root/autodl-tmp/mask "
        "--lut1 /root/autodl-tmp/render_code/A_characterization/display_model/datai_ipv35_3.mat "
        "--lut2 /root/autodl-tmp/render_code/A_characterization/display_model/datai_ipv30_phase2_3.mat "
        "--out /root/autodl-tmp/render_code/I_render_stimuli_python/_tmp_out/compare_phase12_app_smoke.xlsx "
        "--limit 2 --dbg-first"
    )
    print("=== [cmd] " + cmd.split("&& ")[-1][:120] + " ... ===", flush=True)
    out, err = run(ssh, cmd)
    print("=== STDOUT ===")
    print(out[-6000:] if len(out) > 6000 else out)
    if err.strip():
        print("=== STDERR ===")
        print(err[-4000:])
    ssh.close()

if __name__ == "__main__":
    main()
