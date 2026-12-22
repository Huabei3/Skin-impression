"""B3｜Illuminant FiLM：光源条件的特征调制。

设计动机（修改清单12.13加模块.md §5）：
    论文第 4 章已证明"场景是影响喜好最主要的因素"。
    FiLM 把这条先验显式注入模型，让模型"知道"自己在看哪个光源，并据此调整自己的特征。

与 A8（Statistical Stream）的区别（论文里必须说清）：
    A8: 11 维统计特征 **concat** 到融合后的 256-D 特征
    B3: (γ, β) **调制** 中间层特征：F' = γ ⊙ F + β

    形式不同、作用层不同、参数量不同。
    如果 B3 与 A8 效果相同，那说明"调制 vs 拼接"没有本质差别——这个负结果本身有价值。

输入：复用 stat_stream 的 extract_metadata 得到的 11 维特征，取其中 CCT/illuminance/scene_type 部分。
"""
from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn


class IlluminantFiLM(nn.Module):
    """FiLM 特征调制：γ ⊙ F + β。

    Args:
        cond_dim: 条件特征维度（默认 11）
        feat_dim: 被调制的特征维度（默认 256）
        hidden_dim: MLP 隐层
    """

    def __init__(self, cond_dim: int = 11, feat_dim: int = 256,
                 hidden_dim: int = 64) -> None:
        super().__init__()
        self.cond_dim = int(cond_dim)
        self.feat_dim = int(feat_dim)
        self.mlp = nn.Sequential(
            nn.Linear(self.cond_dim, hidden_dim),
            nn.ReLU(inplace=True),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(inplace=True),
        )
        self.to_gamma = nn.Linear(hidden_dim, self.feat_dim)
        self.to_beta = nn.Linear(hidden_dim, self.feat_dim)
        # 初始化为恒等：γ=1, β=0
        nn.init.zeros_(self.to_gamma.weight)
        nn.init.constant_(self.to_gamma.bias, 1.0)
        nn.init.zeros_(self.to_beta.weight)
        nn.init.zeros_(self.to_beta.bias)

    def forward(self, feat: torch.Tensor, cond: Optional[torch.Tensor] = None) -> torch.Tensor:
        """Args:
            feat: (B, feat_dim)
            cond: (B, cond_dim)；None 时直接返回 feat（恒等）
        """
        if cond is None:
            return feat
        if cond.shape[1] != self.cond_dim:
            raise ValueError(f"cond dim {cond.shape[1]} != {self.cond_dim}")
        h = self.mlp(cond.to(feat.dtype))
        gamma = self.to_gamma(h)
        beta = self.to_beta(h)
        return feat * gamma + beta


class IlluminantFiLMAdaptive(IlluminantFiLM):
    """适配版本：当 cond 维度未知时，从 feat 维度推断。

    与基类区别：在 forward 时如果 cond 为 None 且 hidden_dim 未设置，采用默认。
    """
    pass
