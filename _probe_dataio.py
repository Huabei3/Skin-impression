import scipy.io as sio
import numpy as np
import pandas as pd
import glob, os

base = r"D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project"

def show_mat(path, name):
    print(f"\n===== {name} =====")
    print("  path:", path)
    if not os.path.exists(path):
        print("  [NOT FOUND]")
        return
    print("  size MB:", round(os.path.getsize(path)/1e6, 2))
    try:
        whos = sio.whosmat(path)
        for v in whos:
            print(f"    var={v[0]:20s} shape={v[1]} dtype={v[2]}")
    except Exception as e:
        print("  whosmat error:", repr(e))

# LUT files
dm = os.path.join(base, "A_characterization", "display_model")
show_mat(os.path.join(dm, "datai_ipv18_3.mat"), "datai_ipv18_3 (正向 LUT)")
show_mat(os.path.join(dm, "data_ipv30_phase2_3.mat"), "data_ipv30_phase2_3 (逆向 LUT)")
show_mat(os.path.join(dm, "data_ipv35_3.mat"), "data_ipv35_3 (逆向 LUT)")

# C_Lpara
show_mat(os.path.join(base, "I_render_stimuli", "aveSkinByHand2", "i", "C_Lpara", "1C_L_para.mat"), "1C_L_para")
show_mat(os.path.join(base, "I_render_stimuli", "aveSkinByHand2", "i", "C_Lpara", "f07C_L_para.mat"), "f07C_L_para")

# aveLab
show_mat(os.path.join(base, "I_render_stimuli", "documents", "aveSkin", "i", "aveLab_D65_1.mat"), "aveLab_D65_1")
show_mat(os.path.join(base, "I_render_stimuli", "documents", "aveSkin", "i", "aveLab_D65_3.mat"), "aveLab_D65_3")

# XYZ
xyz_dir = r"D:\work\VIVOSkinExpe\original_image_XYZ\f01i"
fs = sorted(glob.glob(os.path.join(xyz_dir, "*.mat")))
print(f"\n===== XYZ f01i =====")
print("  n files:", len(fs))
for f in fs[:3]:
    print("  ", os.path.basename(f), round(os.path.getsize(f)/1e6, 2), "MB")
if fs:
    show_mat(fs[0], "XYZ sample (f01i first file)")

# xlsx
xl = os.path.join(base, "I_render_stimuli", "points_added_33.xlsx")
print(f"\n===== points_added_33.xlsx =====")
df = pd.read_excel(xl, header=None)
print("  shape:", df.shape, "dtype:", df.dtypes.astype(str).unique())
print(df.head(8).to_string())
print("  ...")
print(df.tail(8).to_string())
