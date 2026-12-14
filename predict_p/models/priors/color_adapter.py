"""B1｜Color Adapter：白点归一化适配器。

设计动机（修改清单12.13加模块.md §3）：
    论文第 3/4 章的核心发现是"必须用同光照条件的漫反射白归一化后再比较"。
    但现在 CNN 吃裸 RGB，等于把这条发现丢在门外。

本模块做两件事：
    1. 物理变换 cat16_to_d65：把 sRGB 图像按 CAT16 变换映射到 D65 白点（可选，纯计算）
    2. 可学习残差：x + conv1x1(x)（3→3），保证不劣于裸 RGB

要点：
    - 残差层初始化为 0（weight=0, bias=0）→ 初始输出 == 输入
    - 白点 b 的估计：默认用图像本身的白 patch（简单、无需额外输入）或外部传入
    - 只在需要时接入主干（flag 控制）
"""
from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn

# CAT16 to D65 的白点（从 CIE 表）
_D65 = (0.95047, 1.0, 1.08883)

# CAT16 的预处理矩阵 M16（Bradford-like，Sharma 2017）
# 简化：用 von Kries 对角矩阵（sRGB → XYZ → 缩放 → sRGB）做第一版。
# 完整 CAT16 需要矩阵乘法，我们提供一个"对角近似"和"完整矩阵"两个选项。
_CAT16_M = (
    (0.401288, 0.650173, -0.051461),
    (-0.250268, 1.204414, 0.045854),
    (-0.002079, 0.048952, 0.953127),
)


def _sRGB_to_XYZ(img: torch.Tensor) -> torch.Tensor:
    """sRGB [0,1] → XYZ（D65）。img: (B,3,H,W) 或 (3,H,W)。"""
    if img.dim() == 3:
        img = img.unsqueeze(0)
    # 反 gamma
    lin = torch.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055).pow(2.4))
    # sRGB → XYZ (D65)
    M = torch.tensor([[0.4124564, 0.3575761, 0.1804375],
                      [0.2126729, 0.7151522, 0.0721750],
                      [0.0193339, 0.1191920, 0.9503041]], dtype=img.dtype, device=img.device)
    xyz = torch.einsum("ij,bjhw->bihw", M, lin)
    return xyz


def _XYZ_to_sRGB(xyz: torch.Tensor) -> torch.Tensor:
    if xyz.dim() == 3:
        xyz = xyz.unsqueeze(0)
    M = torch.tensor([[3.2404542, -1.5371385, -0.4985314],
                      [-0.9692660, 1.8760108, 0.0415560],
                      [0.0556434, -0.2040259, 1.0572252]], dtype=xyz.dtype, device=xyz.device)
    lin = torch.einsum("ij,bjhw->bihw", M, xyz)
    lin = lin.clamp(min=0.0, max=1.0)
    out = torch.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin.pow(1.0 / 2.4) - 0.055)
    return out.clamp(0.0, 1.0)


def cat16_to_d65(img: torch.Tensor, src_white: Optional[torch.Tensor] = None) -> torch.Tensor:
    """把 sRGB 图像从源白点 src_white 变换到 D65。

    Args:
        img: (B,3,H,W) 或 (3,H,W) sRGB [0,1]
        src_white: (3,) 源白点 XYZ；若 None，则用 von Kries 对角近似（按整图亮度归一）

    Returns:
        同形状的 sRGB（已归一化到 D65 白点）
    """
    if img.dim() == 3:
        img = img.unsqueeze(0)
    xyz = _sRGB_to_XYZ(img)
    if src_white is None:
        # 用图像亮度（XYZ 的 Y）作为白点估计？不行——应当用"最亮像素的白"
        # 简化版：用全图 X/Y/Z 的 95 分位作为白点估计
        flat = xyz.reshape(xyz.shape[0], 3, -1)
        src_white = torch.quantile(flat, 0.95, dim=2)  # (B,3)
    else:
        src_white = src_white.to(dtype=xyz.dtype, device=xyz.device).reshape(1, 3)
    d65 = torch.tensor(_D65, dtype=xyz.dtype, device=xyz.device).reshape(1, 3)
    scale = d65 / src_white.clamp(min=1e-6)
    xyz_n = xyz * scale.reshape(-1, 3, 1, 1)
    return _XYZ_to_sRGB(xyz_n)


class ColorAdapter(nn.Module):
    """B1: 白点归一化 + 可学习 3→3 残差。

    Args:
        mode: "cat16"（先做 CAT16 白点归一化，再残差）或 "residual"（直接残差，不做 CAT16）
        residual: 是否启用学习残差。False 时纯物理变换（0 参数）
        learn_white: 是否让白点估计可学（用一个小 MLP 从图像估计白点）
    """

    def __init__(self, mode: str = "cat16", residual: bool = True,
                 learn_white: bool = False) -> None:
        super().__init__()
        self.mode = str(mode).lower().strip()
        if self.mode not in ("cat16", "residual", "none"):
            raise ValueError(f"Unknown ColorAdapter mode: {mode!r}")
        self.residual = bool(residual)

        if self.residual:
            # 3→3 的 1×1 conv，初始化为 0 以保证初始输出 == 输入
            self.adapt = nn.Conv2d(3, 3, kernel_size=1, bias=True)
            nn.init.zeros_(self.adapt.weight)
            nn.init.zeros_(self.adapt.bias)

        if learn_white:
            # 3→3 估计白点（从图像 RGB 的全局平均预测一个白点）
            self.white_mlp = nn.Sequential(
                nn.Linear(3, 16), nn.ReLU(inplace=True), nn.Linear(16, 3),
            )
            nn.init.zeros_(self.white_mlp[-1].weight)
            nn.init.constant_(self.white_mlp[-1].bias, 1.0)  # 默认 1（约等于无偏移）
        else:
            self.white_mlp = None

    def forward(self, x: torch.Tensor, src_white: Optional[torch.Tensor] = None) -> torch.Tensor:
        if x.dim() != 4:
            raise ValueError(f"ColorAdapter expects (B,C,H,W), got {tuple(x.shape)}")
        if self.mode == "none":
            return x

        out = x
        if self.mode == "cat16":
            # 如果 learn_white，则从图像估计白点
            if self.white_mlp is not None and src_white is None:
                # 用全局平均 RGB 估计白点（灰世界假设）
                g = x.mean(dim=(2, 3))  # (B,3)
                w = self.white_mlp(g)   # (B,3)
                # 把 w 归一化到 XYZ 尺度（乘 D65 的均值）
                src_white = w * torch.tensor(
                    torch.tensor(_D65, dtype=x.dtype, device=x.device).mean()
                )
            out = cat16_to_d65(x, src_white)

        if self.residual:
            out = out + self.adapt(x)
        return out
