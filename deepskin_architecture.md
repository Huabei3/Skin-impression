# deepskin 项目网络架构详解

## 一、项目包含两个子项目

| 子项目 | 路径 | 用途 | 核心区别 |
|--------|------|------|----------|
| **predict_p** | `predict_p/` | 皮肤喜好度评分预测 | **单任务**：只输出 score；**双流**（无统计流） |
| **facial_preference** | `facial_preference/` | 完整人脸颜色喜好度预测 | **双任务**：score + LAB中心坐标；**三流**（含统计流） |

---

## 二、predict_p 总体架构（双流融合）

```
输入: face_rgb(224×224×3) + face_uv(64×64×2) + global_rgb(224×224×3)
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
    FaceStream           GlobalStream         (无 StatStream)
   (面部细节流)          (全局场景流)
   output: 256D          output: 256D
         │                    │
         └────────┬───────────┘
                  ▼
           TwoStreamFusion
          (2-way gated fusion)
           output: 256D
                  │
                  ▼
             ScoreHead
           [128→64→1]
                  │
                  ▼
            score_logits (B, 1)  → sigmoid → 喜好度评分 [0,1]
```

**数据流**：3个输入 → 2个特征提取流 → 门控融合 → 评分头 → 单一输出值。

---

## 三、FaceStream 的三种变体（model_variant）

这是架构的核心设计差异：

| Variant | 输入 | UV分支 | 注意力机制 | forward 签名 |
|---------|------|--------|-----------|-------------|
| **v1** | face_rgb + face_uv | ✅ CNN或MLP | ✅ RGB-UV 注意力加权 | `(face_rgb, face_uv)` |
| **v2** | face_rgb + face_uv | ✅ CNN或MLP（单通道） | ❌ 无注意力 | `(face_rgb, face_uv)` |
| **v3** | **仅 face_rgb** | ❌ 完全移除 | ❌ 无 | `(face_rgb)` |

### 3.1 v3 内部结构（纯 RGB）

```
FaceStreamV3:
  face_rgb (B,3,224,224)
      │
      ▼
  RGBBranch (backbone=simple_cnn)
      │  SimpleCNNBackbone: [32,64,128,256] 通道
      │  每个通道: Conv→BN→ReLU ×2 + stride=2下采样
      │  AdaptiveAvgPool2d → Flatten → Linear(256)→BN→ReLU→Dropout
      │  output: 256D
      ▼
  fusion: Linear(256→256)→BN→ReLU
      │  output: 256D
      ▼
  face_features (B, 256)
```

### 3.2 v1/v2 内部 UV 处理

UV 输入首先转换为 **对数比值** `log(R/G)`, `log(B/G)` → 归一化到 [0,1] → 计算 **2D 直方图**（64×64 bins）→ 送入 `UVBranchMLP`（展平 4096D → 512→256→128）或 `UVBranch`（深度可分离卷积 [32,64,128,128]）。

### 3.3 v1 的注意力机制（AttentiveFaceStream）

```python
# RGB 和 UV 特征拼接后，通过一个小的注意力网络生成 2 个权重
attention: Linear(rgb_dim+uv_dim → 128) → ReLU → Linear(128 → 2) → Softmax
# 然后用权重对 RGB 和 UV 特征做逐元素乘法
fused_input = [rgb_feats × w_rgb, uv_feats × w_uv]
```

---

## 四、GlobalStream

```
global_rgb (B,3,224,224)
    │
    ▼
backbone (simple_cnn)
    │  SimpleCNNBackbone: [32,64,128,256] 通道
    │  与 FaceStream RGB 共享相同结构但不共享权重
    │  AdaptiveAvgPool2d → Flatten → Linear(256)→BN→ReLU→Dropout
    │  output: 256D
    ▼
global_features (B, 256)
```

支持的 backbone：

| Backbone | 特点 |
|----------|------|
| `simple_cnn` | 轻量级，无预训练 |
| `mobilenet_v3_small` | 移动端优化 |
| `mobilenet_v3_large` | 更大容量 |
| `efficientnet_b0` | 高效架构 |

---

## 五、TwoStreamFusion（门控融合）

```
face_features (B,256)          global_features (B,256)
      │                                │
      ▼                                ▼
  Linear(256→256)                 Linear(256→256)
      │                                │
      └─────────┬──────────────────────┘
                ▼
           concat → (B, 512)
                │
                ▼
           Gate: Linear(512→256)→ReLU→Linear(256→2)→Softmax
                │  输出 2 个权重 w_face, w_global
                ▼
           fused = w_face * face_proj + w_global * global_proj
                │
                ▼
           Linear(256→256)→BN→ReLU→Dropout(0.3)
                │
                ▼
           output (B, 256)
```

**核心机制**：自适应门控 —— 网络自己学习在每个样本上给 face 流和 global 流各分配多少权重，而非简单 concat 或相加。

---

## 六、ScoreHead

```
input (B, 256)
    │
    ▼
Linear(256→128)→BN→ReLU→Dropout(0.3)
    │
    ▼
Linear(128→64)→BN→ReLU→Dropout(0.3)
    │
    ▼
Linear(64→1)
    │
    ▼
score_logits (B, 1)   →  sigmoid  →  喜好度评分 ∈ [0,1]
```

---

## 七、SimpleCNNBackbone 详细结构

```python
SimpleCNNBackbone(in_channels=3, channels=[32, 64, 128, 256], out_dim=256):

  Layer 1: ConvBNAct(3→32, 3×3, stride=2) + ConvBNAct(32→32, 3×3, stride=1)   # 112×112
  Layer 2: ConvBNAct(32→64, 3×3, stride=2) + ConvBNAct(64→64, 3×3, stride=1)   # 56×56
  Layer 3: ConvBNAct(64→128, 3×3, stride=2) + ConvBNAct(128→128, 3×3, stride=1) # 28×28
  Layer 4: ConvBNAct(128→256, 3×3, stride=1) + ConvBNAct(256→256, 3×3, stride=1) # 28×28

  AdaptiveAvgPool2d(1) → Flatten → Linear(256→256)→BN→ReLU→Dropout(0.2)
```

每个 `ConvBNAct` = Conv2d(kernel=3, bias=False) → BatchNorm2d → ReLU(inplace)

---

## 八、模型参数规模估算

以 v3 + simple_cnn×2 为例：

| 模块 | 参数量（约） |
|------|------------|
| FaceStream (SimpleCNN + 投影) | ~0.5M |
| GlobalStream (SimpleCNN + 投影) | ~0.5M |
| TwoStreamFusion | ~0.2M |
| ScoreHead | ~0.05M |
| **总计** | **~1.25M** |

这是一个非常轻量的模型（对比：ResNet50 单 backbone 就有 ~25M 参数）。

---

## 九、配置文件对应关系

`config.py` 中 `MODEL` 字典的结构与模块映射：

| 配置路径 | 对应模块 | 关键参数 |
|----------|---------|---------|
| `MODEL.face_stream.rgb_backbone` | FaceStream → RGBBranch | `simple_cnn` / `resnet50` / `efficientnet_b0` |
| `MODEL.face_stream.rgb_pretrained` | RGBBranch 预训练 | `True` / `False` |
| `MODEL.face_stream.rgb_feature_dim` | RGBBranch 输出维度 | `256` |
| `MODEL.face_stream.uv_branch_type` | FaceStream → UVBranch | `mlp` / `cnn` |
| `MODEL.face_stream.uv_hist_bins` | UV 直方图 bins | `64` |
| `MODEL.face_stream.uv_log_ratio` | UV 对数比变换 | `True` / `False` |
| `MODEL.face_stream.uv_feature_dim` | UVBranch 输出维度 | `128` |
| `MODEL.global_stream.backbone` | GlobalStream | `simple_cnn` / `mobilenet_v3_small` / `mobilenet_v3_large` |
| `MODEL.global_stream.feature_dim` | GlobalStream 输出维度 | `256` |
| `MODEL.fusion.fusion_dim` | TwoStreamFusion | `256` |
| `MODEL.fusion.dropout` | TwoStreamFusion Dropout | `0.3` |
| `MODEL.prediction_heads.preference_score.hidden_dims` | ScoreHead 隐藏层 | `[128, 64]` |
| `MODEL_VARIANT` | FaceStream 变体选择 | `v1` / `v2` / `v3` |

---

## 十、forward 调用链

```python
# PredictPNetwork.forward(face_rgb, face_uv, global_rgb)

face_features = self.face_stream(face_rgb, face_uv)    # v3 只需要 face_rgb
global_features = self.global_stream(global_rgb)
fused = self.fusion(face_features, global_features)
score_logits = self.score_head(fused)                   # (B, 1)
```

---

## 十一、所有 nn.Module 类清单

| 类名 | 文件 | 功能 |
|------|------|------|
| `ConvBNAct` | `models/backbones.py` | Conv→BN→ReLU 基础块 |
| `SimpleCNNBackbone` | `models/backbones.py` | 4层轻量CNN |
| `RGBBranch` | `models/face_stream.py` | RGB 特征提取（包装 backbone + 投影） |
| `DWSeparableBlock` | `models/face_stream.py` | 深度可分离卷积块（UV CNN分支用） |
| `UVBranch` | `models/face_stream.py` | UV 直方图 CNN 分支 |
| `UVBranchMLP` | `models/face_stream.py` | UV 直方图 MLP 分支 |
| `FaceStream` | `models/face_stream.py` | 基础面部流（RGB+UV，无注意力） |
| `AttentiveFaceStream` | `models/face_stream.py` | 注意力面部流（RGB+UV 加权） |
| `FaceStreamV2` | `models/face_stream.py` | 单通道UV直方图，无注意力 |
| `FaceStreamV3` | `models/face_stream.py` | **纯RGB，无UV分支** |
| `GlobalStream` | `models/global_stream.py` | 全局场景流 |
| `TwoStreamFusion` | `models/fusion.py` | 双流门控融合 |
| `ScoreHead` | `models/heads.py` | 评分预测头 |
| `PredictPNetwork` | `models/network.py` | **顶层网络**（组装所有模块） |
| `ScoreOnlyLoss` | `loss.py` | BCE + SmoothL1 + Pearson 混合损失 |
