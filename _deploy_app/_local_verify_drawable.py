# -*- coding: utf-8 -*-
"""本地验证: 用 AndroidStudio drawable (结构A) 跑 compare_phase12_app.py f01i limit2, 与 MATLAB 参考对比。
并对比 drawable vs rendered_python 的 f01ih3k_01 文件哈希。"""
import os, sys, io, hashlib, subprocess
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

PROJ = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"
SCRIPT = os.path.join(PROJ, "I_render_stimuli_python", "compare_phase12_app.py")
P1 = r"D:\work\VIVOSkinExpe\toMax\rendered_2max"
P2_ANDROID = r"D:\work\AndroidStudio"
MASK = os.path.join(PROJ, "I_render_stimuli", "mask")
LUT1 = os.path.join(PROJ, "A_characterization", "display_model", "datai_ipv35_3.mat")

# 找 lut2
cands = [
    r"D:\work\VIVOSkin_phase2\display\model_interp\datai_ipv30_phase2_3.mat",
    os.path.join(PROJ, "A_characterization", "display_model", "datai_ipv30_phase2_3.mat"),
]
LUT2 = next((c for c in cands if os.path.isfile(c)), None)
print("lut2 =", LUT2)
if not LUT2:
    print("[err] lut2 未找到"); sys.exit(1)

OUT = os.path.join(os.path.dirname(__file__), "_local_drawable_smoke.xlsx")

cmd = [
    sys.executable, SCRIPT,
    "--p1-root", P1, "--p2-root", P2_ANDROID,
    "--mask-root", MASK, "--lut1", LUT1, "--lut2", LUT2,
    "--out", OUT, "--subs", "f01i", "--limit", "2", "--dbg-first",
]
print(">>>", " ".join(cmd))
r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
print(r.stdout[-5000:])
if r.stderr.strip():
    print("STDERR:", r.stderr[-3000:])
print("exit:", r.returncode)

# md5 对比 drawable vs rendered_python
def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()

d1 = os.path.join(P2_ANDROID, "f01i", "app", "src", "main", "res", "drawable", "f01ih3k_01.jpg")
d2 = os.path.join(PROJ, "I_render_stimuli_python", "rendered_python", "phase2", "i", "f01i")
d2f = [f for f in os.listdir(d2) if "H3K_01" in f][0]
print("\n=== md5 对比 ===")
print(f"drawable  f01ih3k_01.jpg      : {md5(d1) if os.path.isfile(d1) else 'MISS'}")
print(f"rendered_python {d2f}: {md5(os.path.join(d2, d2f)) if os.path.isfile(os.path.join(d2, d2f)) else 'MISS'}")
