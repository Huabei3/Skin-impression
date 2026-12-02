# -*- coding: utf-8 -*-
"""v3: N 个并发 worker，每 worker 一条长连接 + 复用 sftp，共享文件队列。
预创建全部 model 目录；按文件队列拉取。测速。
用法: python _ssh_upload_drawable3.py [model...]
"""
import paramiko, os, sys, io, time, threading
from queue import Queue
from concurrent.futures import ThreadPoolExecutor

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"
SRC = r"D:\work\AndroidStudio"
DST = "/root/autodl-tmp/android_drawable"
RELDIR = "app/src/main/res/drawable"
WORKERS = 4

def main():
    models = sys.argv[1:] if len(sys.argv) > 1 else None
    if models is None:
        models = sorted([t for t in os.listdir(SRC)
                         if len(t) == 4 and t[0] in "fm" and t[1:3].isdigit() and t[3] in "ir"])
    print(f"models: {len(models)} {models}")

    # 收集文件
    files = []
    for m in models:
        sd = os.path.join(SRC, m, RELDIR)
        if not os.path.isdir(sd):
            print(f"[skip] {m}: drawable 不存在")
            continue
        for f in sorted(os.listdir(sd)):
            if f.lower().endswith(".jpg"):
                files.append((m, f))
    total = sum(os.path.getsize(os.path.join(SRC, m, RELDIR, f)) for m, f in files)
    print(f"待传 {len(files)} 文件, {total/1e9:.2f} GB")

    # 预创建全部目录
    ssh0 = paramiko.SSHClient()
    ssh0.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh0.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    mk = "; ".join([f"mkdir -p {DST}/{m}/{RELDIR}" for m in models])
    ssh0.exec_command(mk)[1].read()
    ssh0.close()
    print("预创建目录 OK")

    q = Queue()
    for it in files:
        q.put(it)
    done = [0]
    ok_bytes = [0]
    fail = []
    lock = threading.Lock()
    t0 = time.time()

    def worker():
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
        sftp = ssh.open_sftp()
        try:
            while True:
                try:
                    m, f = q.get_nowait()
                except Exception:
                    break
                lp = os.path.join(SRC, m, RELDIR, f)
                rp = f"{DST}/{m}/{RELDIR}/{f}"
                ok = False
                for attempt in range(3):
                    try:
                        sftp.put(lp, rp)
                        ok = True
                        break
                    except Exception as e:
                        if attempt == 2:
                            fail.append((m, f, str(e)))
                        else:
                            time.sleep(1)
                if ok:
                    with lock:
                        done[0] += 1
                        ok_bytes[0] += os.path.getsize(lp)
                        if done[0] % 500 == 0:
                            el = time.time() - t0
                            print(f"  [{done[0]}/{len(files)}] {el:.0f}s  "
                                  f"{ok_bytes[0]/1e6/el:.1f}MB/s  "
                                  f"预计剩 {total*el/max(ok_bytes[0],1)-el:.0f}s", flush=True)
        finally:
            sftp.close()
            ssh.close()

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(worker) for _ in range(WORKERS)]
        for f in futs:
            f.result()

    el = time.time() - t0
    print(f"=== 完成 {done[0]}/{len(files)} 文件, {total/1e9:.2f}GB, {el:.0f}s, "
          f"{ok_bytes[0]/1e6/el:.1f}MB/s, 失败 {len(fail)} ===")
    for m, f, e in fail[:10]:
        print(f"  [fail] {m}/{f}: {e}")

if __name__ == "__main__":
    main()
