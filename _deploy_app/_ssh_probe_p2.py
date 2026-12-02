# -*- coding: utf-8 -*-
"""探测云上 p2 目录结构 + f01i 文件列表/哈希；对比本地 p2 目录。"""
import paramiko, os, hashlib

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"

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

    cmd = (
        "echo '=== 云上 p2 顶层 ==='; ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/; "
        "echo; echo '=== 云上 phase2/i/f01i ==='; ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/phase2/i/f01i/ | head -30; "
        "echo; echo '=== 云上 rs/f01r (前15) ==='; ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/rs/f01r/ | head -15; "
        "echo; echo '=== 云上 f01i 全部 jpg 数 ==='; ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/phase2/i/f01i/*.jpg | wc -l; "
        "echo; echo '=== 云上 f01ih3k_01 相关文件 ==='; ls /root/autodl-tmp/render_code/I_render_stimuli/rendered_python/phase2/i/f01i/ | grep -i 'h3k_01' "
    )
    stdin, stdout, stderr = ssh.exec_command(cmd)
    print(stdout.read().decode("utf-8", "replace"))
    print(stderr.read().decode("utf-8", "replace"))
    ssh.close()

    print("\n=== 本地 p2 目录探测 ===")
    local_candidates = [
        r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered_python",
    ]
    for root in local_candidates:
        print(f"-- {root}: {'存在' if os.path.isdir(root) else '不存在'}")
        if os.path.isdir(root):
            for sub in os.listdir(root)[:20]:
                print("   ", sub)

    # 若本地有 phase2/i/f01i，列出并哈希 h3k_01 文件
    lp2 = os.path.join(local_candidates[0], "phase2", "i", "f01i")
    if os.path.isdir(lp2):
        files = sorted(os.listdir(lp2))
        print(f"\n=== 本地 phase2/i/f01i ({len(files)} 文件, 前 30) ===")
        for fn in files[:30]:
            print("   ", fn)
        for fn in files:
            if "h3k_01" in fn.lower():
                fp = os.path.join(lp2, fn)
                print(f"   [md5] {fn}: {md5(fp)}")
    else:
        print(f"\n本地 {lp2} 不存在")

if __name__ == "__main__":
    main()
