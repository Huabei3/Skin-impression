"""用 output_cfd_new 替换 output_cfd，并抽查列。"""
import os
import shutil

BASE = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1"
old, new = os.path.join(BASE, "output_cfd"), os.path.join(BASE, "output_cfd_new")
try:
    shutil.rmtree(old)
    os.rename(new, old)
    print("已替换 output_cfd")
except Exception as e:
    print("替换失败（可能仍被占用）:", e)

from openpyxl import load_workbook

p = os.path.join(old, "ablation_lab_vec_v3", "predict_p_SA", "results", "test_results.xlsx")
wb = load_workbook(p, read_only=True)
for an in ["01Preference", "05Youth"]:
    rows = wb[f"RawData_{an}"].iter_rows(min_row=1, max_row=2, values_only=True)
    head = next(rows)
    d = dict(zip(head, next(rows)))
    print(f"{an:14s} pred_L={d['pred_L']:.3f} ori_L={d['ori_L']:.3f} "
          f"ori_a={d['ori_a']:.3f} ori_b={d['ori_b']:.3f} de00_ori={d['de00_ori']} "
          f"target_L={d['target_L']} de00_target={d['de00_target']}")
wb.close()
