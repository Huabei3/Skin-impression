"""Patch topiq_arch.py v2: manually load backbone from local torch hub cache."""
fpath = "/root/autodl-tmp/iqa_pytorch_train/pyiqa/archs/topiq_arch.py"
with open(fpath) as f:
    content = f.read()

# Remove the previous v1 patch if present
old_v1 = """            # Patched: load backbone from local torch hub cache to avoid HF download
            # resnet50-19c8e357.pth is in ~/.cache/torch/hub/checkpoints/
            local_ckpt = os.path.expanduser('~/.cache/torch/hub/checkpoints/resnet50-19c8e357.pth')
            pretrained_cfg = None
            if backbone_pretrain and os.path.exists(local_ckpt):
                pretrained_cfg = {'file': local_ckpt}
            self.semantic_model = timm.create_model(
                semantic_model_name, pretrained=backbone_pretrain,
                pretrained_cfg=pretrained_cfg, features_only=True
            )"""

old_original = """            self.semantic_model = timm.create_model(
                semantic_model_name, pretrained=backbone_pretrain, features_only=True
            )"""

# Strategy: create backbone without pretrained (random init), then manually load weights
# This avoids both HF hub download AND weights_only=True issue
new_code = """            # Patched: create backbone without pretrained to skip HF download,
            # then manually load from local torch hub cache
            self.semantic_model = timm.create_model(
                semantic_model_name, pretrained=False, features_only=True
            )
            if backbone_pretrain:
                local_ckpt = os.path.expanduser('~/.cache/torch/hub/checkpoints/resnet50-19c8e357.pth')
                if os.path.exists(local_ckpt):
                    state_dict = torch.load(local_ckpt, map_location='cpu', weights_only=False)
                    # timm saves under 'state_dict' key in hub checkpoints, or directly
                    if 'state_dict' in state_dict:
                        state_dict = state_dict['state_dict']
                    self.semantic_model.load_state_dict(state_dict, strict=False)
                    print(f'[CFANet] Loaded backbone from local cache: {local_ckpt}')
                else:
                    print(f'[CFANet] WARNING: local checkpoint not found: {local_ckpt}')"""

# Replace v1 with original first (if v1 exists)
if old_v1 in content:
    content = content.replace(old_v1, old_original)
    print("Reverted v1 patch -> original")

# Now apply v2 patch
if old_original in content:
    content = content.replace(old_original, new_code)
    with open(fpath, 'w') as f:
        f.write(content)
    print("v2 patch applied!")
else:
    print("ERROR: original pattern not found!")
    # Show context
    with open(fpath) as f:
        lines = f.readlines()
        for i in range(298, 316):
            if i < len(lines):
                print(f"  L{i+1}: {lines[i].rstrip()}")

# Verify
with open(fpath) as f:
    for i, line in enumerate(f, 1):
        if 'Patched' in line or 'local_ckpt' in line or 'pretrained=False' in line:
            print(f"  L{i}: {line.rstrip()}")
