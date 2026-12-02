# -*- coding: utf-8 -*-
"""v2: 每 model 一个 SFTP 连接，model 内串行 put。保守连接数，测速。
用法: python _ssh_upload_drawable2.py [model...]  (不传则全部 40 model)"""
import paramiko, os, sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"
SRC = r"D:\work\AndroidStudio"
DST = "/root/autodl-tmp/android_drawable"
RELDIR = "app/src/main/res/drawable"   # 必须正斜杠，Linux 端路径

def upload_model(ssh, m):
    """返回 (count, bytes)"""
    sd = os.path.join(SRC, m, RELDIR)
    if not os.path.isdir(sd):
        return (0, 0, f"[skip] {m}: drawable 不存在")
    files = sorted(f for f in os.listdir(sd) if f.lower().endswith(".jpg"))
    rdir = f"{DST}/{m}/{RELDIR}"
    ssh.exec_command(f"mkdir -p {rdir}")[1].read()
    n, b = 0, 0
    sftp = ssh.open_sftp()
    try:
        for f in files:
            lp = os.path.join(sd, f)
            rp = f"{rdir}/{f}"
            for attempt in range(3):
                try:
                    sftp.put(lp, rp)
                    b += os.path.getsize(lp)
                    n += 1
                    break
                except Exception as e:
                    if attempt == 2:
                        return (n, b, f"[fail] {m}/{f}: {e}")
                    time.sleep(1)
                    try:
                        sftp.close()
                    except Exception:
                        pass
                    sftp = ssh.open_sftp()
    finally:
        try:
            sftp.close()
        except Exception:
            pass
    return (n, b, None)

def main():
    models = sys.argv[1:] if len(sys.argv) > 1 else None
    if models is None:
        models = sorted([t for t in os.listdir(SRC)
                         if len(t) == 4 and t[0] in "fm" and t[1:3].isdigit() and t[3] in "ir"])
    print(f"models: {len(models)}")

    t_start = time.time()
    for m in models:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
        t0 = time.time()
        n, b, err = upload_model(ssh, m)
        el = time.time() - t0
        ssh.close()
        speed = b / 1e6 / max(el, 0.1)
        status = f"{n} 文件 {b/1e6:.0f}MB {el:.0f}s {speed:.1f}MB/s"
        if err:
            status += " | " + err
        print(f"  [{m}] {status}", flush=True)
    el = time.time() - t_start
    print(f"=== 总计 {el:.0f}s ===")

if __name__ == "__main__":
    main()
