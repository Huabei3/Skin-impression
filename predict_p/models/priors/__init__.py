"""物理先验模块（B1 / B2 / B3）—— 迭代分支 feat/priors-b1b2b3。

这三个模块**不接入主干的 network.py**，只在独立分支上开发与单测。
等 LOSO 双实验跑完并归档后，再在 `icme/merge` 上接入并做消融。

模块：
    B1 ColorAdapter       输入的白点归一化适配器（3→3 残差）
    B2 SkinMaskPooling    肤色掩膜加权池化（替代 AdaptiveAvgPool2d）
    B3 IlluminantFiLM     光源条件的特征调制（γ, β）
"""
from .color_adapter import ColorAdapter, cat16_to_d65
from .skin_mask_pool import SkinMaskPooling
from .illuminant_film import IlluminantFiLM

__all__ = [
    "ColorAdapter",
    "cat16_to_d65",
    "SkinMaskPooling",
    "IlluminantFiLM",
]
