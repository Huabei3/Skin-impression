# -*- coding: utf-8 -*-
"""探测 inst1 云端状态: 代码目录文件、旧脚本轴序、数据路径、conda env。"""
import paramiko, stat as _stat, sys

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

def run(ssh, cmd, timeout=60):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    return out, err

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    print("=== [ok] 已连接 inst1 ===", flush=True)

    CODE = "/root/autodl-tmp/render_code/I_render_stimuli_python"
    out, err = run(ssh, f"ls -la {CODE}")
    print(f"=== 代码目录 {CODE} ===")
    print(out)
    if err.strip():
        print("ERR:", err)

    # 检查云上 compare_phase12.py 是否含轴序修复
    for pat in ["rgb[:, [1, 0, 2]]", "wd65_scaled_of"]:
        out, err = run(ssh, f"grep -c '{pat}' {CODE}/compare_phase12.py 2>/dev/null; echo ---; grep -c '{pat}' {CODE}/compare_phase12_app.py 2>/dev/null")
        print(f"=== grep '{pat}' (compare_phase12.py / compare_phase12_app.py) ===")
        print(out)

    # 数据路径
    paths = [
        "/root/autodl-tmp/rendered_2max",
        "/root/autodl-tmp/render_code/I_render_stimuli/rendered_python",
        "/root/autodl-tmp/mask",
        "/root/autodl-tmp/render_code/A_characterization/display_model/datai_ipv35_3.mat",
        "/root/autodl-tmp/render_code/A_characterization/display_model/datai_ipv30_phase2_3.mat",
    ]
    print("=== 数据路径 ===")
    out, err = run(ssh, " ; ".join([f"test -e '{p}' && echo 'OK  {p}' || echo 'MISS {p}'" for p in paths]))
    print(out)

    # 统计
    out, err = run(ssh, f"find /root/autodl-tmp/rendered_2max -name '*.jpg' | wc -l; "
                        f"find /root/autodl-tmp/render_code/I_render_stimuli/rendered_python -name '*.jpg' | wc -l")
    print("=== jpg 计数 (p1 / p2) ===")
    print(out)

    # conda env
    out, err = run(ssh, "source /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin && python -c \"import cv2, numpy, pandas, scipy, openpyxl; print('cv2', cv2.__version__); print('numpy', numpy.__version__); print('ok')\"")
    print("=== conda env ===")
    print(out)
    if err.strip():
        print("ERR:", err)

    ssh.close()

if __name__ == "__main__":
    main()
