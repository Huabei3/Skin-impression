"""Patch topiq_arch.py to load backbone from local torch hub cache."""
import os

# Read original file
fpath = "/root/autodl-tmp/iqa_pytorch_train/pyiqa/archs/topiq_arch.py"
with open(fpath) as f:
    content = f.read()

# The line we need to patch:
#   self.semantic_model = timm.create_model(
#       semantic_model_name, pretrained=backbone_pretrain, features_only=True
#   )
# Replace with version that uses local pretrained_cfg to avoid HF hub download

old = """            self.semantic_model = timm.create_model(
                semantic_model_name, pretrained=backbone_pretrain, features_only=True
            )"""

new = """            # Patched: load backbone from local torch hub cache to avoid HF download
            # resnet50-19c8e357.pth is in ~/.cache/torch/hub/checkpoints/
            local_ckpt = os.path.expanduser('~/.cache/torch/hub/checkpoints/resnet50-19c8e357.pth')
            pretrained_cfg = None
            if backbone_pretrain and os.path.exists(local_ckpt):
                pretrained_cfg = {'file': local_ckpt}
            self.semantic_model = timm.create_model(
                semantic_model_name, pretrained=backbone_pretrain,
                pretrained_cfg=pretrained_cfg, features_only=True
            )"""

if old in content:
    content = content.replace(old, new)
    with open(fpath, 'w') as f:
        f.write(content)
    print("Patch applied successfully!")
    # Verify
    with open(fpath) as f:
        for i, line in enumerate(f, 1):
            if 'Patched' in line or 'local_ckpt' in line or 'pretrained_cfg' in line:
                print(f"  L{i}: {line.rstrip()}")
else:
    print("WARNING: old pattern not found. File may already be patched or different.")
    # Show what's around line 304
    with open(fpath) as f:
        lines = f.readlines()
        for i in range(298, 312):
            if i < len(lines):
                print(f"  L{i+1}: {lines[i].rstrip()}")
