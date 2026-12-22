"""
Global stream module (local copy for predict_p).

Statistical stream is intentionally NOT included here.
"""

from typing import Dict

import torch
import torch.nn as nn
import torchvision.models as models

from .backbones import SimpleCNNBackbone


class GlobalStream(nn.Module):
    def __init__(self, config: Dict):
        super().__init__()
        global_config = config["MODEL"]["global_stream"]
        backbone_name = global_config.get("backbone", "mobilenet_v3_small")
        pretrained = bool(global_config.get("pretrained", True))

        if backbone_name == "simple_cnn":
            feat_dim = int(global_config.get("feature_dim", 256))
            self.backbone = SimpleCNNBackbone(in_channels=3, out_dim=feat_dim)
            self.feature_projector = nn.Identity()
            self.output_dim = feat_dim
            from .priors import SkinMaskPooling
            self._skin_pool = SkinMaskPooling(fallback_to_avg=True)   # B2
            return
        if backbone_name == "resnet50":
            net = models.resnet50(pretrained=pretrained)
            in_features = net.fc.in_features
            self.backbone = nn.Sequential(*list(net.children())[:-1])
        elif backbone_name == "mobilenet_v3_small":
            self.backbone = models.mobilenet_v3_small(pretrained=pretrained)
            in_features = self.backbone.classifier[0].in_features
            self.backbone.classifier = nn.Identity()
        elif backbone_name == "mobilenet_v3_large":
            self.backbone = models.mobilenet_v3_large(pretrained=pretrained)
            in_features = self.backbone.classifier[0].in_features
            self.backbone.classifier = nn.Identity()
        elif backbone_name == "efficientnet_b0":
            self.backbone = models.efficientnet_b0(pretrained=pretrained)
            in_features = self.backbone.classifier[1].in_features
            self.backbone.classifier = nn.Identity()
        else:
            raise ValueError(f"Unsupported global backbone: {backbone_name}")
        # 7.2: 给已加载预训练的全图骨干打标记（network._initialize_weights 据此跳过）
        if pretrained:
            from .backbones import state_dict_sha256 as _sdsha
            try:
                self.backbone.pretrained_info = {
                    "pretrained": True, "backbone": backbone_name,
                    "state_dict_sha256": _sdsha(self.backbone)}
            except Exception:  # noqa: BLE001
                self.backbone.pretrained_info = {"pretrained": True, "backbone": backbone_name}

        feat_dim = int(global_config.get("feature_dim", 256))
        self.feature_projector = nn.Sequential(
            nn.Linear(in_features, feat_dim),
            nn.BatchNorm1d(feat_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )
        self.output_dim = feat_dim
        # B2: 掩膜加权池化模块（无参数，只在 skin_mask 传入时使用）
        from .priors import SkinMaskPooling
        self._skin_pool = SkinMaskPooling(fallback_to_avg=True)

    def forward(self, x: torch.Tensor, skin_mask: torch.Tensor | None = None) -> torch.Tensor:
        """B2：若传了 skin_mask（(B,1,H,W) 或 (B,H,W) 且值为 0/1），
        用 SkinMaskPooling 对主干特征做掩膜加权池化（替代简单平均），再进投影。"""
        if skin_mask is not None:
            feats = self.backbone.features(x) if hasattr(self.backbone, "features") else None
            if feats is not None:
                pooled = self._skin_pool(feats, skin_mask)   # (B, C)
                # 与 SimpleCNNBackbone.forward 一致：pool → proj（不能漏 proj）
                if hasattr(self.backbone, "proj"):
                    pooled = self.backbone.proj(pooled)
                return self.feature_projector(pooled)
        features = self.backbone(x)
        if features.ndim > 2:
            features = features.view(features.size(0), -1)
        return self.feature_projector(features)

    def forward_tokens(self, x: torch.Tensor) -> torch.Tensor:
        """返回 token 序列 (B, N, C)，用于 true_cross_attn。仅 simple_cnn backbone 支持。"""
        fn = getattr(self.backbone, "forward_tokens", None)
        if fn is None:
            raise ValueError("GlobalStream.forward_tokens requires simple_cnn backbone")
        return fn(x)
