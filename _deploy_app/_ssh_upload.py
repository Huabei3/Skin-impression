# -*- coding: utf-8 -*-
"""上传 compare_phase12_app.py + 覆盖 compare_phase12.py + 保险覆盖依赖到 inst1。上传后 md5 校验。"""
import paramiko, hashlib, os

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"
LOCAL_DIR = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
REMOTE_DIR = "/root/autodl-tmp/render_code/I_render_stimuli_python"
FILES = [
    "compare_phase12_app.py",
    "compare_phase12.py",
    "data_io.py",
    "mask.py",
    "color_utils.py",
]

def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    sftp = ssh.open_sftp()
    print(f"=== 上传 {len(FILES)} 个文件到 {REMOTE_DIR} ===")
    for fn in FILES:
        lp = os.path.join(LOCAL_DIR, fn)
        rp = f"{REMOTE_DIR}/{fn}"
        sftp.put(lp, rp)
        # 远端 md5 校验
        stdin, stdout, stderr = ssh.exec_command(f"md5sum {rp}")
        r_md5 = stdout.read().decode().split()[0]
        l_md5 = md5(lp)
        status = "OK" if r_md5 == l_md5 else "!!! MD5 MISMATCH !!!"
        print(f"  {fn}: local={l_md5[:10]}... remote={r_md5[:10]}... {status}")
    sftp.close()
    # 上传后确认轴序修复在远端
    stdin, stdout, stderr = ssh.exec_command(
        f"grep -n 'rgb\\[:, \\[1, 0, 2\\]\\]' {REMOTE_DIR}/compare_phase12.py")
    print("=== 远端 compare_phase12.py 轴序修复确认 ===")
    print(stdout.read().decode())
    ssh.close()

if __name__ == "__main__":
    main()
