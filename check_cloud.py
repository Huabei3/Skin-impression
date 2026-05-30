"""同步所有修改 + 最终验证 SA 人种划分"""
import paramiko

host = "connect.westd.seetacloud.com"
port = 41123
user = "root"
pwd = "VULYLA/HdU6r"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(host, port=port, username=user, password=pwd)

# 同步文件
sftp = ssh.open_sftp()
for f in ["predict_p/data/dataset.py", "predict_p/train.py"]:
    local = rf"d:\work\VIVOSkinExpe\deepskin\{f}"
    remote = f"/root/autodl-tmp/deepskin/{f}"
    sftp.put(local, remote)
    print(f"Synced: {f}")
sftp.close()

# 最终验证脚本 - 模拟 --race SA 的完整流程
verify_script = r"""
import sys
sys.path.insert(0, "/root/autodl-tmp/deepskin")
from predict_p.data.dataset import FacialPreferenceDataset
from pathlib import Path

face_rgb_root = Path("/root/autodl-tmp/rendered_face")
face_uv_root = Path("/root/autodl-tmp/rendered_face_uv")
gt_excel_path = Path("/root/autodl-tmp/gt/toMax_gt.xlsx")
global_rgb_root = Path("/root/autodl-tmp/rendered_2max")

i_scenes = ["h3k","h4k","h5k","h6k","h7k","h8k","hd65",
            "l3k","l4k","l5k","l6k","l7k","l8k","ld65",
            "m3k","m4k","m5k","m6k","m7k","m8k","md65"]
r_scenes = ["rs%02d" % s for s in range(1,15)]

# SA: test=m08, valid=f08rrs02+f08rrs04, model_ids=["07","08"]
test_prefixes = ["m08i" + s for s in i_scenes] + ["m08r" + s for s in r_scenes]
valid_prefixes = ["f08rrs02", "f08rrs04"]
model_ids = ["07", "08"]  # SA 人种编号

train_ds = FacialPreferenceDataset(
    face_rgb_root=face_rgb_root, face_uv_root=face_uv_root,
    gt_excel_path=gt_excel_path, split="train", transform=None,
    seed=666, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15,
    allowed_ids=model_ids, global_rgb_root=global_rgb_root,
    split_strategy="manual_prefix", load_uv=True,
    valid_prefixes=valid_prefixes, test_prefixes=test_prefixes,
    split_export_path="/root/autodl-tmp/deepskin/predict_p/output/test_split_SA.xlsx",
)

val_ds = FacialPreferenceDataset(
    face_rgb_root=face_rgb_root, face_uv_root=face_uv_root,
    gt_excel_path=gt_excel_path, split="val", transform=None,
    seed=666, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15,
    allowed_ids=model_ids, global_rgb_root=global_rgb_root,
    split_strategy="manual_prefix", load_uv=True,
    valid_prefixes=valid_prefixes, test_prefixes=test_prefixes,
)

test_ds = FacialPreferenceDataset(
    face_rgb_root=face_rgb_root, face_uv_root=face_uv_root,
    gt_excel_path=gt_excel_path, split="test", transform=None,
    seed=666, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15,
    allowed_ids=model_ids, global_rgb_root=global_rgb_root,
    split_strategy="manual_prefix", load_uv=True,
    valid_prefixes=valid_prefixes, test_prefixes=test_prefixes,
)

print("=== SA (South Asian) ===")
print("train:", len(train_ds), "samples")
print("val:  ", len(val_ds), "samples")
print("test: ", len(test_ds), "samples")
total = len(train_ds) + len(val_ds) + len(test_ds)
print("total:", total)

# 交集检查
train_items = list(train_ds.data_items)
val_items = list(val_ds.data_items)
test_items = list(test_ds.data_items)

train_names = {it["original_name"] for it in train_items}
val_names = {it["original_name"] for it in val_items}
test_names = {it["original_name"] for it in test_items}

print("train & val:", len(train_names & val_names))
print("train & test:", len(train_names & test_names))
print("val & test:", len(val_names & test_names))

# 场景检查
train_scenes = sorted(set(it["scene_person"] for it in train_items))
val_scenes = sorted(set(it["scene_person"] for it in val_items))
test_scenes = sorted(set(it["scene_person"] for it in test_items))
print("train scenes:", train_scenes)
print("val scenes:", val_scenes)
print("test scenes:", test_scenes)

# 验证只含 SA 人种编号
all_ids = set()
for it in train_items + val_items + test_items:
    sp = it["scene_person"]
    all_ids.add(sp[:3])
print("all model IDs:", sorted(all_ids))

# 验证 test 只有 m08
assert test_scenes == ["m08i", "m08r"], "test scenes wrong!"
# 验证 val 只有 f08rrs02+f08rrs04
val_prefixes = set()
for it in val_items:
    on = str(it.get("original_name", ""))
    p = on.rsplit("_",1)
    val_prefixes.add(p[0] if len(p)==2 and p[1].isdigit() else on)
print("val prefixes:", sorted(val_prefixes))
assert val_prefixes == {"f08rrs02", "f08rrs04"}, "val prefixes wrong!"
# 验证 train 不含 m08
assert "m08i" not in train_scenes and "m08r" not in train_scenes, "m08 in train!"
# 验证交集为 0
assert len(train_names & val_names) == 0
assert len(train_names & test_names) == 0
assert len(val_names & test_names) == 0

print("=== ALL CHECKS PASSED ===")
"""

sftp = ssh.open_sftp()
with sftp.file("/root/autodl-tmp/verify_split.py", "w") as f:
    f.write(verify_script)
sftp.close()

stdin, stdout, stderr = ssh.exec_command("/root/miniconda3/envs/deepskin/bin/python /root/autodl-tmp/verify_split.py")
out = stdout.read().decode()
err = stderr.read().decode()
print(out)
if err:
    print("STDERR:", err)

ssh.close()
