from __future__ import annotations

import hashlib
from typing import Dict, List, Optional

import torch
import torch.nn as nn


def state_dict_sha256(model: nn.Module, keys=None) -> str:
    """7.1 验收：对（选定的）参数逐个张量取类型+形状+原始字节的 SHA-256。

    用于「加载后 vs 参考权重」「训练一步后 vs 加载时」的哈希比对。
    """
    items = model.state_dict().items() if keys is None else (
        (k, model.state_dict()[k]) for k in keys)
    h = hashlib.sha256()
    for k, v in sorted(items):
        h.update(k.encode("utf-8"))
        if torch.is_tensor(v):
            b = v.detach().to("cpu").contiguous()
            h.update(str(b.dtype).encode())
            h.update(str(tuple(b.shape)).encode())
            h.update(b.numpy().tobytes())
    return h.hexdigest()


def _timm_pretrained_info(model: nn.Module, timm_name: str, pretrained: bool) -> Dict[str, object]:
    """记录实际权重版本/文件哈希（7.1 要求：明确 timm 模型、具体权重版本和文件哈希）。"""
    info: Dict[str, object] = {"timm_model": timm_name, "pretrained": bool(pretrained)}
    if not pretrained:
        return info
    try:
        # timm 的 pretrained_cfg 里有 hf_hub_id / architecture 等可溯源字段
        pcfg = getattr(model, "pretrained_cfg", None) or {}
        for k in ("architecture", "hf_hub_id", "tag", "recipe", "num_classes"):
            if k in pcfg:
                info[k] = pcfg[k]
    except Exception:  # noqa: BLE001
        pass
    return info


class ConvBNAct(nn.Module):
    def __init__(
        self,
        in_channels: int,
        out_channels: int,
        kernel_size: int = 3,
        stride: int = 1,
        padding: Optional[int] = None,
    ) -> None:
        super().__init__()
        if padding is None:
            padding = kernel_size // 2
        self.net = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=kernel_size, stride=stride, padding=padding, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class SimpleCNNBackbone(nn.Module):
    """
    Lightweight CNN backbone (no pretrained weights).

    Returns a pooled feature vector of shape (B, out_dim).
    """

    def __init__(self, in_channels: int = 3, channels: Optional[List[int]] = None, out_dim: int = 256) -> None:
        super().__init__()
        if channels is None:
            channels = [32, 64, 128, 256]
        if not channels:
            raise ValueError("channels must be non-empty")

        layers: List[nn.Module] = []
        c_in = int(in_channels)
        for i, c_out in enumerate(channels):
            stride = 2 if i < 3 else 1
            layers.append(ConvBNAct(c_in, int(c_out), kernel_size=3, stride=stride))
            layers.append(ConvBNAct(int(c_out), int(c_out), kernel_size=3, stride=1))
            c_in = int(c_out)

        self.features = nn.Sequential(*layers)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.proj = nn.Sequential(
            nn.Flatten(1),
            nn.Linear(c_in, int(out_dim)),
            nn.BatchNorm1d(int(out_dim)),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )
        self.out_dim = int(out_dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.features(x)
        x = self.pool(x)
        return self.proj(x)

    def forward_tokens(self, x: torch.Tensor) -> torch.Tensor:
        """返回 token 序列 (B, N, C)，不经过 pool/proj。用于 true_cross_attn 融合。"""
        feats = self.features(x)  # (B, C, H, W)
        B, C, H, W = feats.shape
        return feats.view(B, C, H * W).transpose(1, 2)  # (B, N, C)


# ============================================================
# Phase 0 新增: MobileNetV3 / ViT / Swin / CLIP backbones
# 所有新 backbone 通过 --rgb-backbone 参数选择
# 不加参数 → 回退到原有 simple_cnn
# ============================================================

class MobileNetV3Backbone(nn.Module):
    """MobileNetV3-Small 或 Large backbone (torchvision)."""
    def __init__(self, variant: str = "small", pretrained: bool = True, out_dim: int = 256) -> None:
        super().__init__()
        import torchvision.models as models
        if variant == "small":
            weights = models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
            net = models.mobilenet_v3_small(weights=weights)
            in_features = net.classifier[0].in_features  # 576
        elif variant == "large":
            net = models.mobilenet_v3_large(pretrained=pretrained)
            in_features = net.classifier[0].in_features  # 960
        else:
            raise ValueError(f"Unknown MobileNetV3 variant: {variant}")
        net.classifier = nn.Identity()
        self.backbone = net
        self.out_dim = int(out_dim)
        self.pretrained_info = {"pretrained": bool(pretrained), "variant": variant}
        if pretrained:
            self.pretrained_info["state_dict_sha256"] = state_dict_sha256(net)
        self.proj = nn.Sequential(
            nn.Linear(in_features, int(out_dim)),
            nn.BatchNorm1d(int(out_dim)),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        feats = self.backbone(x)
        if feats.ndim > 2:
            feats = feats.view(feats.size(0), -1)
        return self.proj(feats)

    def freeze_backbone(self) -> None:
        for p in self.backbone.parameters():
            p.requires_grad_(False)

    def unfreeze_backbone(self) -> None:
        for p in self.backbone.parameters():
            p.requires_grad_(True)


class ViTBackbone(nn.Module):
    """ViT-B/16 backbone (timm). 默认 frozen encoder. 输出 CLS token.

    7.1：`pretrained=True` 时必须真的加载到 ImageNet 权重（失败即 raise），
    不再静默退化成「冻结随机权重」。加载后记录 `pretrained_info`
    （timm 模型名 + 权重版本 + 加载后 state_dict 的 SHA-256）。
    """
    def __init__(self, pretrained: bool = True, out_dim: int = 256, freeze: bool = True) -> None:
        super().__init__()
        try:
            import timm
        except ImportError:
            raise ImportError("ViT backbone requires timm: pip install timm")
        self.backbone = timm.create_model("vit_base_patch16_224", pretrained=False, num_classes=0)
        self.pretrained_info = {"timm_model": "vit_base_patch16_224", "pretrained": bool(pretrained)}
        if pretrained:
            # 7.1：pretrained=True 必须真的加载到权重，失败即 raise，不得静默退化成随机权重。
            # 顺序：① timm 正常路径（在线/缓存完整）→ ② 本地 HF 缓存 safetensors 直读（离线兜底）。
            self._load_pretrained_weights()
        self.pretrained_info["state_dict_sha256"] = state_dict_sha256(self.backbone)
        in_features = self.backbone.embed_dim  # 768
        self.out_dim = int(out_dim)
        self.proj = nn.Sequential(
            nn.Linear(in_features, int(out_dim)),
            nn.BatchNorm1d(int(out_dim)),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )
        if freeze:
            self.freeze_backbone()

    def _load_pretrained_weights(self) -> None:
        """7.1：加载 ViT 预训练权重；失败时抛错，不静默降级。

        顺序：① 本地 HF 缓存 safetensors 直读（离线、快、无网络超时）；② timm 正常路径。
        """
        import glob, os
        home = os.path.expanduser("~")
        hf_home = os.environ.get("HF_HOME", os.path.join(home, ".cache/huggingface"))
        pat = os.path.join(hf_home, "hub", "models--timm--vit_base_patch16_224.augreg2_in21k_ft_in1k",
                           "snapshots", "*", "model.safetensors")
        files = glob.glob(pat)
        first_err = None
        if files:
            try:
                from safetensors.torch import load_file
                sd = load_file(files[0])
                missing, unexpected = self.backbone.load_state_dict(sd, strict=False)
                missing = [k for k in missing if "head" not in k and "classifier" not in k]
                if missing:
                    raise RuntimeError(f"cached weights missing keys: {missing[:5]}")
                self.pretrained_info.update({"source": "hf-cache", "file": files[0]})
                return
            except Exception as e:  # noqa: BLE001
                first_err = e
        try:
            import timm
            m = timm.create_model("vit_base_patch16_224", pretrained=True, num_classes=0)
            self.backbone = m
            self.pretrained_info = _timm_pretrained_info(m, "vit_base_patch16_224", True)
            self.pretrained_info["source"] = "timm"
            return
        except Exception as e:  # noqa: BLE001
            second_err = e
        raise RuntimeError(
            "ViT 预训练权重加载失败（7.1 要求：缺权重直接报错，不得静默退化为随机权重）。"
            f" cache: {type(first_err).__name__ if first_err else 'FileNotFoundError'}: {first_err}; "
            f" timm: {type(second_err).__name__}: {second_err}"
        ) from second_err

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        feats = self.backbone(x)
        if feats.ndim > 2:
            feats = feats.view(feats.size(0), -1)
        return self.proj(feats)

    def freeze_backbone(self) -> None:
        for p in self.backbone.parameters():
            p.requires_grad_(False)

    def unfreeze_backbone(self) -> None:
        for p in self.backbone.parameters():
            p.requires_grad_(True)


class SwinTBackbone(nn.Module):
    """Swin-Tiny backbone (timm). 默认 frozen encoder."""
    def __init__(self, pretrained: bool = True, out_dim: int = 256, freeze: bool = True) -> None:
        super().__init__()
        try:
            import timm
        except ImportError:
            raise ImportError("Swin backbone requires timm: pip install timm")
        self.backbone = timm.create_model("swin_tiny_patch4_window7_224", pretrained=pretrained, num_classes=0)
        self.pretrained_info = _timm_pretrained_info(self.backbone, "swin_tiny_patch4_window7_224", pretrained)
        self.pretrained_info["state_dict_sha256"] = state_dict_sha256(self.backbone)
        in_features = self.backbone.num_features  # 768
        self.out_dim = int(out_dim)
        self.proj = nn.Sequential(
            nn.Linear(in_features, int(out_dim)),
            nn.BatchNorm1d(int(out_dim)),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )
        if freeze:
            self.freeze_backbone()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        feats = self.backbone(x)
        if feats.ndim > 2:
            feats = feats.view(feats.size(0), -1)
        return self.proj(feats)

    def freeze_backbone(self) -> None:
        for p in self.backbone.parameters():
            p.requires_grad_(False)

    def unfreeze_backbone(self) -> None:
        for p in self.backbone.parameters():
            p.requires_grad_(True)


class CLIPBackbone(nn.Module):
    """CLIP ViT-B/32 visual encoder (open_clip). 默认 frozen."""
    def __init__(self, pretrained: bool = True, out_dim: int = 256, freeze: bool = True) -> None:
        super().__init__()
        try:
            import open_clip
        except ImportError:
            raise ImportError("CLIP backbone requires open_clip: pip install open_clip_torch")
        self.clip_model, _, _ = open_clip.create_model_and_transforms(
            "ViT-B-32", pretrained="openai" if pretrained else None
        )
        self.visual = self.clip_model.visual
        in_features = self.visual.output_dim  # 512
        self.out_dim = int(out_dim)
        self.proj = nn.Sequential(
            nn.Linear(in_features, int(out_dim)),
            nn.BatchNorm1d(int(out_dim)),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )
        if freeze:
            self.freeze_backbone()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        feats = self.visual(x)
        if feats.ndim > 2:
            feats = feats.view(feats.size(0), -1)
        return self.proj(feats)

    def freeze_backbone(self) -> None:
        for p in self.visual.parameters():
            p.requires_grad_(False)

    def unfreeze_backbone(self) -> None:
        for p in self.visual.parameters():
            p.requires_grad_(True)


# ============================================================
# Backbone 工厂函数 (统一接口)
# ============================================================

def create_backbone(
    backbone_name: str, pretrained: bool = True, feature_dim: int = 256, freeze: bool = False
) -> nn.Module:
    """根据名称创建 backbone 实例，统一返回 nn.Module with .out_dim."""
    bn = str(backbone_name).lower().strip()
    if bn == "simple_cnn":
        return SimpleCNNBackbone(in_channels=3, out_dim=feature_dim)
    elif bn in ("mobilenet_v3_small", "mobilenet_v3s"):
        return MobileNetV3Backbone(variant="small", pretrained=pretrained, out_dim=feature_dim)
    elif bn in ("mobilenet_v3_large", "mobilenet_v3l"):
        return MobileNetV3Backbone(variant="large", pretrained=pretrained, out_dim=feature_dim)
    elif bn in ("vit_b_16", "vit_b16", "vit"):
        return ViTBackbone(pretrained=pretrained, out_dim=feature_dim, freeze=freeze)
    elif bn in ("swin_t", "swin_tiny"):
        return SwinTBackbone(pretrained=pretrained, out_dim=feature_dim, freeze=freeze)
    elif bn in ("clip_vit_b32", "clip"):
        return CLIPBackbone(pretrained=pretrained, out_dim=feature_dim, freeze=freeze)
    else:
        raise ValueError(
            f"Unknown backbone: {backbone_name!r}. "
            f"Supported: simple_cnn, mobilenet_v3_small, mobilenet_v3_large, "
            f"vit_b_16, swin_t, clip_vit_b32"
        )

