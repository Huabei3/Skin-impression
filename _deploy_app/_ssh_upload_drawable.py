# -*- coding: utf-8 -*-
"""上传 AndroidStudio drawable 到 inst1（结构 A: {model}/app/src/main/res/drawable/）。
多线程 SFTP。可指定 models 子集；传完后打印耗时与速度，便于估算全量。"""
import paramiko, os, sys, io, time, threading
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HOST, PORT, USER, PWD = "connect.westc.seetacloud.com", 54536, "root", "HfzVla8XwNaD"
SRC = r"D:\work\AndroidStudio"
DST = "/root/autodl-tmp/android_drawable"   # 云端 drawable 根（结构 A）
RELDIR = os.path.join("app", "src", "main", "res", "drawable")
WORKERS = 8

def main():
    models = sys.argv[1:] if len(sys.argv) > 1 else None
    if models is None:
        models = sorted([t for t in os.listdir(SRC)
                         if len(t) == 4 and t[0] in "fm" and t[1:3].isdigit() and t[3] in "ir"])
    print(f"models 数: {len(models)}: {models}")

    # 收集待传文件
    files = []
    for m in models:
        sd = os.path.join(SRC, m, RELDIR)
        if not os.path.isdir(sd):
            print(f"[skip] {m}: drawable 不存在")
            continue
        for f in os.listdir(sd):
            if f.lower().endswith(".jpg"):
                files.append((m, f))
    total = sum(os.path.getsize(os.path.join(SRC, m, RELDIR, f)) for m, f in files)
    print(f"待传 {len(files)} 文件, {total/1e9:.2f} GB")

    # 确保云端目录
    ssh0 = paramiko.SSHClient()
    ssh0.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh0.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    ssh0.exec_command(f"mkdir -p {DST}")[1].read()
    ssh0.close()

    t0 = time.time()
    done = [0]
    lock = threading.Lock()

    def work(item):
        m, f = item
        lp = os.path.join(SRC, m, RELDIR, f)
        rp = f"{DST}/{m}/{RELDIR}/{f}"
        sftp = None
        for attempt in range(2):
            try:
                # 每线程独立连接
                ssh = paramiko.SSHClient()
                ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                ssh.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
                sftp = ssh.open_sftp()
                # 确保远程父目录
                ssh.exec_command(f"mkdir -p {DST}/{m}/{RELDIR}")[1].read()
                sftp.put(lp, rp)
                sftp.close()
                ssh.close()
                with lock:
                    done[0] += 1
                    if done[0] % 500 == 0:
                        el = time.time() - t0
                        print(f"  [{done[0]}/{len(files)}] {el:.0f}s  {el*len(files)/max(done[0],1)/60:.1f}min 预计总时")
                return None
            except Exception as e:
                if sftp:
                    try: sftp.close()
                    except Exception: pass
                if attempt == 1:
                    return (m, f, str(e))
                time.sleep(2)
        return (m, f, "unknown")

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(work, it) for it in files]
        for fu in as_completed(futs):
            r = fu.result()
            if r:
                print(f"  [fail] {r[0]}/{r[1]}: {r[2]}")

    el = time.time() - t0
    mb = total / 1e6
    print(f"=== 完成: {done[0]}/{len(files)} 文件, {total/1e9:.2f} GB, {el:.0f}s, "
          f"平均 {mb/el:.1f} MB/s ===")

if __name__ == "__main__":
    main()
