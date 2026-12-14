"""B2｜Skin-Mask Pooling：肤色掩膜加权池化。

设计动机（修改清单12.13加模块.md §4）：
    现在 global_stream 把整张图（含背景、头发、衣服）平均成一个特征，
    背景的颜色会污染"肤色"的判断。
    "肤色印象"任务只该看皮肤，不看背景/头发/衣物。

做法：
    卷积输出 (B, C, H, W) → 上采样场景级 mask 到 (H, W) → 加权池化
    sum(F * M) / sum(M)

要点：
    - 场景级 mask：`/root/autodl-tmp/mask/{scene_person}/{scene}.JPG`
      F37 已实现定位，命中率 3466/3466 = 100%
    - 同一场景 33 个渲染点共享一张 mask（渲染只改颜色不改形状）
    - 掩膜为空时回退到平均池化 + WARNING
    - 参数量 = 0（纯池化操作）
"""
from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn


class SkinMaskPooling(nn.Module):
    """掩膜加权池化，替代 AdaptiveAvgPool2d。

    Args:
        fallback_to_avg: 当 mask 全为 0 或为 None 时回退到平均池化
        eps: 分母保护
    """

    def __init__(self, fallback_to_avg: bool = True, eps: float = 1e-6) -> None:
        super().__init__()
        self.fallback_to_avg = bool(fallback_to_avg)
        self.eps = float(eps)

    def forward(self, feat: torch.Tensor, mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        """Args:
            feat: (B, C, H, W)
            mask: (B, H, W) 或 (B, 1, H, W)，值 [0,1]。None 时退化为平均池化
        Returns:
            (B, C) 池化后的肤色特征
        """
        if feat.dim() != 4:
            raise ValueError(f"SkinMaskPooling expects (B,C,H,W), got {tuple(feat.shape)}")

        if mask is None:
            return feat.mean(dim=(2, 3))

        m = mask.to(dtype=feat.dtype, device=feat.device)
        if m.dim() == 3:
            m = m.unsqueeze(1)  # (B,1,H,W)
        if m.shape[0] != feat.shape[0]:
            raise ValueError(f"mask batch {m.shape[0]} != feat batch {feat.shape[0]}")
        if m.shape[2:] != feat.shape[2:]:
            # 上采样（最近邻/双线性均可）
            m = nn.functional.interpolate(m, size=feat.shape[2:], mode="nearest")

        denom = m.sum(dim=(2, 3), keepdim=True).clamp_min(self.eps)   # (B,1,1,1)
        if self.fallback_to_avg:
            # 某些样本 mask 全 0 → 用平均池化
            empty = (m.sum(dim=(2, 3), keepdim=True) <= self.eps)
            pooled = (feat * m).sum(dim=(2, 3)) / denom.squeeze(-1).squeeze(-1)
            avg = feat.mean(dim=(2, 3))
            pooled = torch.where(empty.squeeze(-1).squeeze(-1), avg, pooled)
            return pooled
        return (feat * m).sum(dim=(2, 3)) / denom.squeeze(-1).squeeze(-1)
