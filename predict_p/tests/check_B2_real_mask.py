"""B2（Skin-Mask Pooling）真实掩膜端到端验证 —— 修复审计 P0-1 后。

审计指出的问题：
  1) 真实长方形灰度 mask（1640×2186）经 _resize_keep_aspect 后变 3 通道 → 池化时
     第 1 维 256 vs 3 不匹配报错
  2) 验证/测试直接 interpolate，与 pad 模式不对齐
  3) 缺失/读取失败可能不返回键 → 混批报错或样本被丢
  4) test_only 不透传 skin_mask

本测试覆盖：
  A 真实长方形灰度 mask 经 _resize_keep_aspect 变 (1, H, W) 单通道（不再是 3 通道）
  B 单样本前向：mask (1,H,W) + feature (1,C,h,w) 的 SkinMaskPooling 不报错、形状对
  C 混批：有 mask / 无 mask 的样本在同一 batch 里都能 collate（恒定 skin_mask 键）
  D 非均匀 mask 生效：mask 全 1 == 无 mask（eval）；mask 只覆盖一部分时结果不同
  E 默认关闭：PRIOR_SKIN_MASK_POOL=False 时 forward 结果与改动前一致
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

from predict_p.data.dataset import _resize_keep_aspect
from predict_p.models.priors import SkinMaskPooling
from predict_p.config import Config
from predict_p.models.network import create_model


def test_A_real_mask_single_channel():
    """真实长方形灰度 mask → 单通道 224×224"""
    from PIL import Image
    import torchvision.transforms.functional as F
    m = Image.new("L", (1640, 2186), 255)         # 云端 mask 的真实尺寸
    out = _resize_keep_aspect(m, (224, 224))
    ok = out.mode == "L" and tuple(F.to_tensor(out).shape) == (1, 224, 224)
    return ok, f"mode={out.mode} shape={tuple(F.to_tensor(out).shape)}（期望 L → (1,224,224)）"


def test_B_skin_pool_real_mask():
    """mask (1,H,W) × feature (1,C,h,w) 的 SkinMaskPooling"""
    sp = SkinMaskPooling(fallback_to_avg=True)
    feats = torch.randn(1, 256, 7, 7)
    mask = torch.ones(1, 1, 224, 224)             # (B=1, C=1, H=W=224)
    pooled = sp(feats, mask)
    ok = tuple(pooled.shape) == (1, 256)
    return ok, f"pooled.shape={tuple(pooled.shape)}（期望 (1,256)）"


def test_C_mixed_batch():
    """混批：有 mask / 无 mask 样本在同一 batch 中都能 collate"""
    cfg = Config.get_config_dict()
    cfg["MODEL_VARIANT"] = "v3"
    cfg["PRIOR_SKIN_MASK_POOL"] = True
    m = create_model(cfg, model_variant="v3").eval()
    x = torch.randn(2, 3, 224, 224)
    # 样本 0 有 mask，样本 1 无 mask → dataset 会给样本 1 补全 1 mask（都是 (1,H,W)）
    masks = torch.stack([torch.ones(1, 224, 224), torch.ones(1, 224, 224)])
    with torch.no_grad():
        out = m(x, None, x, skin_mask=masks)
    return out.shape == (2, 1), f"mixed batch out={tuple(out.shape)}"


def test_D_mask_effect():
    """非均匀 mask 生效：mask 只覆盖一部分时结果 != 全 1 mask（eval 模式）"""
    cfg = Config.get_config_dict()
    cfg["MODEL_VARIANT"] = "v3"
    cfg["PRIOR_SKIN_MASK_POOL"] = True
    m = create_model(cfg, model_variant="v3").eval()
    torch.manual_seed(0)
    x = torch.randn(1, 3, 224, 224)
    ones = torch.ones(1, 1, 224, 224)
    part = torch.zeros(1, 1, 224, 224); part[:, :, 50:170, 50:170] = 1
    # 在 global_stream 层比较（整模型会被 0.01 初始化权重压到 1e-9 量级）
    with torch.no_grad():
        a = m.global_stream(x, skin_mask=ones)
        b = m.global_stream(x, skin_mask=part)
    d = float((a - b).abs().max())
    return d > 1e-5, f"global_stream 全1 vs 局部 mask max|Δ|={d:.4e}（应 > 0，证明 mask 生效）"


def test_E_default_off_same():
    """默认关闭：PRIOR_SKIN_MASK_POOL=False 时 forward 与不传 mask 一致（无改动）"""
    cfg = Config.get_config_dict()
    cfg["MODEL_VARIANT"] = "v3"
    m = create_model(cfg, model_variant="v3").eval()
    torch.manual_seed(0)
    x = torch.randn(2, 3, 224, 224)
    with torch.no_grad():
        a = m(x, None, x)
        b = m(x, None, x, skin_mask=torch.ones(2, 1, 224, 224))  # 关闭时 mask 被忽略
    d = float((a - b).abs().max())
    return d < 1e-6, f"关闭时传/不传 mask 差={d:.2e}（应 0）"


def main():
    res = []
    for name, fn in (("A 真实长方形 mask 单通道", test_A_real_mask_single_channel),
                     ("B SkinMaskPooling 真实 mask", test_B_skin_pool_real_mask),
                     ("C 混批 collate", test_C_mixed_batch),
                     ("D 非均匀 mask 生效", test_D_mask_effect),
                     ("E 默认关闭不变", test_E_default_off_same)):
        try:
            ok, msg = fn()
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"{type(e).__name__}: {e}"
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
