"""先验证 output_cfd_new，再尝试用重命名完成替换。"""
import os

from openpyxl import load_workbook

BASE = r"D:\work\VIVOSkinExpe\deepskin\results\v3new1"
NEW = os.path.join(BASE, "output_cfd_new")
OLD = os.path.join(BASE, "output_cfd")

p = os.path.join(NEW, "ablation_lab_vec_v3", "predict_p_SA", "results", "test_results.xlsx")
wb = load_workbook(p, read_only=True)
print("新目录抽查：")
for an in ["01Preference", "05Youth"]:
    rows = wb[f"RawData_{an}"].iter_rows(min_row=1, max_row=2, values_only=True)
    head = next(rows)
    d = dict(zip(head, next(rows)))
    print(f"  {an:14s} pred_L={d['pred_L']:.3f} ori_L={d['ori_L']:.3f} ori_a={d['ori_a']:.3f} "
          f"ori_b={d['ori_b']:.3f} de00_ori={d['de00_ori']} target_L={d['target_L']}")
wb.close()

try:
    os.rename(OLD, os.path.join(BASE, "output_cfd_stale"))
    print("旧目录已改名为 output_cfd_stale")
    os.rename(NEW, OLD)
    print("新目录已改名为 output_cfd ✅")
except Exception as e:
    print("替换未完成:", e)
    print("现状:", [n for n in os.listdir(BASE) if n.startswith("output_cfd")])
