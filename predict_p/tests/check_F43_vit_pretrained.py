"""F43（7.1）判别实验：ViT 的权重来源与冻结策略必须可区分、可验证。

判据：
  A pretrained=True 必须真的加载权重（state_dict 与随机初始化不同）且记录 pretrained_info；
  B pretrained=False 走随机初始化（pretrained_info.pretrained=False）；
  C --rgb-weights 的参数契约存在（auto/imagenet/random），train.py 会把它写进 config；
  D 冻结策略：freeze=True 时编码器 requires_grad 全 False；微调时至少一个 True；
  E 冻结骨干在 model.train() 后仍保持 eval 模式（防 BN/Dropout 统计被改写）。
"""
from __future__ import annotations
import sys, inspect
from pathlib import Path
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

# 本机可能没有 tensorboard（trainer.py 顶部 import SummaryWriter）→ 用 _env 垫片
from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

from predict_p.models.backbones import ViTBackbone, state_dict_sha256

def test_A_loaded_weights():
    m = ViTBackbone(pretrained=True, out_dim=64, freeze=True)
    info = getattr(m, "pretrained_info", {})
    h1 = info.get("state_dict_sha256")
    h2 = state_dict_sha256(m.backbone)
    # 必须真的加载到权重：哈希非空、与当前 backbone 一致、且 pretrained_info 有来源
    ok = (info.get("pretrained") is True and h1 and h1 == h2
          and info.get("source") in ("hf-cache", "timm"))
    return ok, f"hash_len={len(str(h1))} source={info.get('source')} 一致={h1==h2}  sha={str(h1)[:16]}"

def test_B_random():
    m = ViTBackbone(pretrained=False, out_dim=64, freeze=True)
    info = getattr(m, "pretrained_info", {})
    return (info.get("pretrained") is False), f"info.pretrained={info.get('pretrained')}"

def test_C_cli_contract():
    import predict_p.train as T
    src = inspect.getsource(T.main)
    ok = '"--rgb-weights"' in src and 'choices=["auto", "imagenet", "random"]' in src \
         and 'config["RGB_WEIGHTS"] = args.rgb_weights' in src
    return ok, f"参数存在={ok}"

def test_D_freeze_semantics():
    f = ViTBackbone(pretrained=False, out_dim=64, freeze=True)
    u = ViTBackbone(pretrained=False, out_dim=64, freeze=False)
    fz = all(not p.requires_grad for p in f.backbone.parameters())
    uz = any(p.requires_grad for p in u.backbone.parameters())
    return fz and uz, f"freeze=True 全冻结={fz}  freeze=False 有可训练={uz}"

def test_E_frozen_stays_eval():
    from predict_p.trainer import Trainer
    import torch.nn as nn
    f = ViTBackbone(pretrained=False, out_dim=64, freeze=True)   # f.backbone = timm encoder (被冻结)
    class _Stream(nn.Module):
        def __init__(self, raw):
            super().__init__()
            self.rgb_branch = nn.Module()
            self.rgb_branch.backbone_raw = raw     # holder = ViTBackbone（含可训练 proj）
    class Holder(nn.Module):
        def __init__(self):
            super().__init__()
            self.face_stream = _Stream(f)
    t = Trainer.__new__(Trainer)          # 只借用方法，不初始化
    t.model = Holder()
    t.model.train()
    t._keep_frozen_backbones_eval()
    # 编码器本体（f.backbone）要 eval；投影层（f.proj，可训练）必须仍是 train
    ok = (not f.backbone.training) and f.proj.training
    return ok, (f"encoder training={f.backbone.training}（期望 False） "
                f"proj.training={f.proj.training}（期望 True，审计 7.1 要求）")

def test_F_ckpt_records_info():
    """7.1：checkpoint 里要带 pretrained_info（来源+哈希），不能只挂在模块上。"""
    from predict_p.trainer import Trainer
    t = Trainer.__new__(Trainer)
    import torch.nn as nn
    from predict_p.models.backbones import ViTBackbone
    f = ViTBackbone(pretrained=False, out_dim=64, freeze=True)
    class _Stream(nn.Module):
        def __init__(self, raw):
            super().__init__()
            self.rgb_branch = nn.Module()
            self.rgb_branch.backbone_raw = raw
    class Holder(nn.Module):
        def __init__(self):
            super().__init__()
            self.face_stream = _Stream(f)
    t.model = Holder()
    info = t._collect_pretrained_info()
    ok = isinstance(info, dict) and "face_rgb" in info and "state_dict_sha256" in info["face_rgb"]
    return ok, f"pretrained_info keys={list(info.keys())}"


def main():
    res = []
    for name, fn in (("A 预训练已加载", test_A_loaded_weights),
                     ("B 随机可区分", test_B_random),
                     ("C CLI 契约", test_C_cli_contract),
                     ("D 冻结语义", test_D_freeze_semantics),
                     ("E 冻结保持 eval", test_E_frozen_stays_eval),
                     ("F ckpt 记录权重信息", test_F_ckpt_records_info)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1

if __name__ == "__main__":
    raise SystemExit(main())
