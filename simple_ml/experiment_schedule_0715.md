# 实验补跑时间表：7.6 → 7.30

**DDL**: 7.15 拿到全部实验结果 / 7.30 论文提交  
**日期**: 2026-07-06

---

## 当前状态

### STIM-CNN (论文第5章) 已有实验

| 实验 | 全部场景平均 Pearson r | 状态 |
|------|------------------------|------|
| STIM-CNN V3 (simple_cnn + 门控融合) | 0.88 | ✅ 主线 |
| STIM-Conventional (解析模型) | 0.74 | ✅ |
| 消融1: 单输出头 | 0.85 | ✅ |
| 消融2: +UV分支 | 0.82 | ✅ |
| 消融3: 移除全局分支 | 0.85 | ✅ |
| 消融4: ResNet50替换 | 0.85 | ✅ |
| MANIQA 对比 | 0.76 | ✅ |

### 问题

论文第5.2节论证逻辑为"STIM-CNN的目的不在于提出新的深度学习架构，而在于验证本数据集是否足以支撑数据驱动的肤色印象预测"。这只能撑住**数据集有用**，无法撑住**为什么选当前架构**。审稿人会质疑：

- 为什么不用 MobileNet、ViT、CLIP 等主流 backbone？
- 为什么选门控融合而非 concat / attention？
- 与其他 SOTA baseline（如 Gao 2024）对比如何？

---

## 实验目标

| 分组 | 内容 | 目的 |
|------|------|------|
| **A** | ① MobileNet backbone ② ViT/Swin Transformer ③ CLIP 多模态 ④ 注意力加权融合 | 支撑"为什么选当前架构" |
| **B** | Gao 2024 (3D LUT quality-guided) 在 deepskin 数据集上复现 | 补充 SOTA baseline 对比 |
| **C** | 基于 A 最优配置的重跑消融实验 | 最终完整消融矩阵 |

---

## Phase 0: 7.6 (今日) — 代码框架搭建

| # | 任务 | 预计耗时 |
|---|------|---------|
| 0.1 | 扩展 `backbones.py` — 添加 `MobileNetV3Small` / `MobileNetV3Large` 作为 face backbone | 1h |
| 0.2 | 添加 `ViTB16` / `SwinT` backbone (timm, frozen encoder) | 1.5h |
| 0.3 | 添加 `CLIPViTB32` feature extractor (open_clip, frozen) | 2h |
| 0.4 | 添加 `SEFusion` / `CrossAttentionFusion` 两种新融合模块 | 2h |
| 0.5 | 编写 Gao 2024 3D LUT 复现代码 (`predict_p/gao2024/`) | 3h |
| 0.6 | 推到云实例并验证所有模块可 import / 可训练 | 1h |

> 云实例: `ssh -p 27417 root@connect.westd.seetacloud.com`  
> 项目路径: `/root/autodl-tmp/deepskin`  
> 环境: `conda activate deepskin`  
> 数据: `DATA=/root/autodl-tmp`, `GT=/root/autodl-tmp/gt/toMax_gt.xlsx`

---

## 网络架构对比分析

### 原始 STIM-CNN V3 架构 (baseline)

```
┌─────────────────────────────────────────────────────────────┐
│                     STIM-CNN V3 (baseline)                   │
├───────────────────────────┬─────────────────────────────────┤
│   Face Stream (人脸分支)   │   Global Stream (全局分支)       │
│                           │                                 │
│  ┌───────────────────┐    │  ┌───────────────────┐          │
│  │   Input: face_rgb  │    │  │ Input: global_rgb  │          │
│  │   224×224×3        │    │  │ 224×224×3         │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│  ┌────────▼──────────┐    │  ┌────────▼──────────┐          │
│  │  SimpleCNN        │    │  │  SimpleCNN        │          │
│  │  Conv: 32→64→     │    │  │  Conv: 32→64→     │          │
│  │  128→256          │    │  │  128→256          │          │
│  │  ~0.31M params    │    │  │  ~0.31M params    │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│  ┌────────▼──────────┐    │  ┌────────▼──────────┐          │
│  │  FC(256→256)+BN   │    │  │  FC(256→256)+BN   │          │
│  │  +ReLU+Drop(0.2)  │    │  │  +ReLU+Drop(0.2)  │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│    256-D feature          │     256-D feature               │
└───────────┬───────────────┴───────────┬─────────────────────┘
            │                           │
            └───────────┬───────────────┘
                        │
            ┌───────────▼───────────────┐
            │    TwoStreamFusion        │
            │                          │
            │  face_proj: FC(256→256)  │
            │  global_proj:FC(256→256) │
            │       concat(512)        │
            │  Gate MLP: 512→256→2     │
            │  Softmax → [w_f, w_g]    │
            │  w_f×f + w_g×g           │
            │  FC(256→256)+BN+ReLU+Dp  │
            └───────────┬──────────────┘
                        │
                  256-D fused
                        │
            ┌───────────▼───────────────────────────┐
            │     10× Multi-Attribute Heads          │
            │  Head_i: FC(256→128→64→1)+BN+ReLU+Dp  │
            │  → [喜好度, 吸引力, 女性化, 友善,      │
            │     年轻, 健康, 真实还原, 环境适配,    │
            │     白皙, 红润]                        │
            └───────────────────────────────────────┘

Total params: ~3.29M  |  Pearson r: 0.88 (all-scene avg)
```

---

### 修改 ① MobileNetV3 作为 face backbone

#### 架构图

```
┌─────────────────────────────────────────────────────────────┐
│        STIM-CNN + MobileNetV3 face backbone                  │
├───────────────────────────┬─────────────────────────────────┤
│   Face Stream (人脸分支)   │   Global Stream (全局分支)       │
│                           │                                 │
│  ┌───────────────────┐    │  ┌───────────────────┐          │
│  │   Input: face_rgb  │    │  │ Input: global_rgb  │          │
│  │   224×224×3        │    │  │ 224×224×3         │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│  ┌────────▼──────────┐    │  ┌────────▼──────────┐          │
│  │  ★ MobileNetV3    │    │  │  SimpleCNN        │          │
│  │  (Small/Large)    │    │  │  (unchanged)      │          │
│  │  ┌─────────────┐  │    │  │  ~0.31M params    │          │
│  │  │Small: ~1.5M  │  │    │  └────────┬──────────┘          │
│  │  │ out: 576-D   │  │    │           │                     │
│  │  │Large: ~4.2M  │  │    │  ┌────────▼──────────┐          │
│  │  │ out: 960-D   │  │    │  │  FC(256→256)+BN   │          │
│  │  └──────┬───────┘  │    │  │  +ReLU+Drop(0.2)  │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│  ┌────────▼──────────┐    │     256-D feature               │
│  │FC(576/960→256)+BN │    │   (unchanged)                   │
│  │+ReLU+Drop(0.2)    │    │                                  │
│  └────────┬──────────┘    │                                  │
│    256-D feature          │                                  │
└───────────┬───────────────┴───────────┬─────────────────────┘
            │                           │
            └───────────┬───────────────┘
                        │
            ┌───────────▼───────────────┐
            │   TwoStreamFusion (不变)   │
            │   face:256 + global:256    │
            │   Gated → 256-D fused      │
            └───────────┬──────────────┘
                        │
            ┌───────────▼───────────────┐
            │   10× Heads (不变)         │
            └───────────────────────────┘

Total params: Small~4.4M / Large~7.1M
```

#### 与原版对比

| 维度 | 原版 (simple_cnn) | MobileNetV3-Small | MobileNetV3-Large |
|------|-------------------|-------------------|-------------------|
| **变动的模块** | `RGBBranch` 中的 `backbone` | 替换为 `mobilenet_v3_small` | 替换为 `mobilenet_v3_large` |
| **特征维度变化** | 256-D 直出 | 576-D → FC→ 256-D | 960-D → FC→ 256-D |
| **参数量** | 0.31M | 1.5M (+1.2M) | 4.2M (+3.9M) |
| **预训练** | ❌ from scratch | ✅ ImageNet pretrained (可选) | ✅ ImageNet pretrained (可选) |
| **全局分支** | 不变 | 不变 | 不变 |
| **融合模块** | 不变 | 不变 | 不变 |
| **heads** | 不变 | 不变 | 不变 |

**设计动机**: MobileNetV3 是移动端主流轻量 backbone，含 SE 注意力模块和 h-swish 激活，在图像分类/质量评价任务中表现优于同参数量 vanilla CNN。如果 MobileNetV3 表现 ≤ simple_cnn，则证明当前轻量 CNN 已足够，更大backbone 只会过拟合。

---

### 修改 ② ViT / Swin-T backbone

#### 架构图

```
┌─────────────────────────────────────────────────────────────┐
│          STIM-CNN + ViT/Swin-T face backbone                  │
├───────────────────────────┬─────────────────────────────────┤
│   Face Stream (人脸分支)   │   Global Stream (全局分支)       │
│                           │                                 │
│  ┌───────────────────┐    │  ┌───────────────────┐          │
│  │   Input: face_rgb  │    │  │ Input: global_rgb  │          │
│  │   224×224×3        │    │  │ 224×224×3         │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│  ┌────────▼──────────┐    │  ┌────────▼──────────┐          │
│  │  ★ ViT-B/16 或    │    │  │  SimpleCNN        │          │
│  │  ★ Swin-T         │    │  │  (unchanged)      │          │
│  │                    │    │  │  ~0.31M params    │          │
│  │  ViT-B/16:        │    │  └────────┬──────────┘          │
│  │  ┌──────────────┐ │    │           │                     │
│  │  │PatchEmbed     │ │    │  ┌────────▼──────────┐          │
│  │  │16×16 pat      │ │    │  │  FC(256→256)+BN   │          │
│  │  │→ 196 tokens   │ │    │  │  +ReLU+Drop(0.2)  │          │
│  │  │+ cls_token    │ │    │  └────────┬──────────┘          │
│  │  ├──────────────┤ │    │           │                     │
│  │  │12× Transformer│ │    │     256-D feature               │
│  │  │Block (768-D)  │ │    │   (unchanged)                   │
│  │  │⚡ FROZEN ⚡   │ │    │                                  │
│  │  ├──────────────┤ │    │                                  │
│  │  │out: 768-D     │ │    │                                  │
│  │  └──────────────┘ │    │                                  │
│  │  Swin-T:          │    │                                  │
│  │  ┌──────────────┐ │    │                                  │
│  │  │Stage1:96-D    │ │    │                                  │
│  │  │Stage2:192-D   │ │    │                                  │
│  │  │Stage3:384-D   │ │    │                                  │
│  │  │Stage4:768-D   │ │    │                                  │
│  │  │⚡ FROZEN ⚡   │ │    │                                  │
│  │  │out: 768-D     │ │    │                                  │
│  │  └──────────────┘ │    │                                  │
│  └────────┬──────────┘    │                                  │
│           │               │                                  │
│  ┌────────▼──────────┐    │                                  │
│  │FC(768→256)+BN     │    │                                  │
│  │+ReLU+Drop(0.2)    │    │                                  │
│  └────────┬──────────┘    │                                  │
│    256-D feature          │                                  │
└───────────┬───────────────┴───────────┬─────────────────────┘
            │                           │
            └───────────┬───────────────┘
                        │
            ┌───────────▼───────────────┐
            │   TwoStreamFusion (不变)   │
            │   Gated → 256-D fused      │
            └───────────┬───────────────┘
                        │
            ┌───────────▼───────────────┐
            │   10× Heads (不变)         │
            └───────────────────────────┘

Total trainable: ViT ~1.7M / Swin ~1.7M (frozen backbone)
Total params:    ViT ~87M  / Swin ~29M  (only ~1.7M trainable)
```

#### 与原版对比

| 维度 | 原版 (simple_cnn) | ViT-B/16 (frozen) | Swin-T (frozen) |
|------|-------------------|-------------------|-----------------|
| **变动的模块** | `RGBBranch.backbone` | 替换为 ViT-B/16 | 替换为 Swin-T |
| **特征维度变化** | 256-D 直出 | 768-D → FC→ 256-D | 768-D → FC→ 256-D |
| **可训练参数** | 0.31M | ~(768×256) ≈ 0.2M | ~(768×256) ≈ 0.2M |
| **总参数(含frozen)** | 0.31M | 86M (frozen) + 0.2M | 28M (frozen) + 0.2M |
| **训练策略** | from scratch | frozen encoder, train head only | frozen encoder, train head only |
| **全局分支** | 不变 | 不变 | 不变 |
| **融合模块** | 不变 | 不变 | 不变 |
| **heads** | 不变 | 不变 | 不变 |

**设计动机**: ViT/Transformer 通过 self-attention 能捕获全局感受野，理论上优于 CNN 的局部感受野。但小数据集下 Transformer 极易过拟合，采用 frozen encoder 策略从 ImageNet-21k 预训练权重提取特征，仅训练少量参数。如果 frozen ViT/Swin 严重低于 simple_cnn，说明预训练的通用特征与本任务的肤色精细判别不兼容。

---

### 修改 ③ CLIP-based feature extractor

#### 架构图

```
┌─────────────────────────────────────────────────────────────┐
│             STIM-CNN + CLIP face feature extractor           │
├───────────────────────────┬─────────────────────────────────┤
│   Face Stream (人脸分支)   │   Global Stream (全局分支)       │
│                           │                                 │
│  ┌───────────────────┐    │  ┌───────────────────┐          │
│  │   Input: face_rgb  │    │  │ Input: global_rgb  │          │
│  │   224×224×3        │    │  │ 224×224×3         │          │
│  └────────┬──────────┘    │  └────────┬──────────┘          │
│           │               │           │                     │
│  ┌────────▼──────────┐    │  ┌────────▼──────────┐          │
│  │  ★ CLIP ViT-B/32  │    │  │  SimpleCNN        │          │
│  │  Visual Encoder   │    │  │  (unchanged)      │          │
│  │                    │    │  │  ~0.31M params    │          │
│  │  ┌──────────────┐ │    │  └────────┬──────────┘          │
│  │  │PatchEmbed     │ │    │           │                     │
│  │  │32×32 pat      │ │    │  ┌────────▼──────────┐          │
│  │  │→ 49 tokens    │ │    │  │  FC(256→256)+BN   │          │
│  │  │+ cls_token    │ │    │  │  +ReLU+Drop(0.2)  │          │
│  │  ├──────────────┤ │    │  └────────┬──────────┘          │
│  │  │12× Transformer│ │    │           │                     │
│  │  │Block (768-D)  │ │    │     256-D feature               │
│  │  │⚡FROZEN⚡     │ │    │   (unchanged)                   │
│  │  ├──────────────┤ │    │                                  │
│  │  │LayerNorm      │ │    │                                  │
│  │  │Linear(768→512)│ │    │                                  │
│  │  │→ 512-D        │ │    │                                  │
│  │  └──────────────┘ │    │                                  │
│  │                    │    │                                  │
│  │  ★ 可选: text     │    │                                  │
│  │  encoder 生成      │    │                                  │
│  │  属性语义嵌入      │    │                                  │
│  │  "白皙的"→512-D   │    │                                  │
│  └────────┬──────────┘    │                                  │
│           │               │                                  │
│  ┌────────▼──────────┐    │                                  │
│  │FC(512→256)+BN     │    │                                  │
│  │+ReLU+Drop(0.2)    │    │                                  │
│  └────────┬──────────┘    │                                  │
│    256-D feature          │                                  │
└───────────┬───────────────┴───────────┬─────────────────────┘
            │                           │
            └───────────┬───────────────┘
                        │
            ┌───────────▼───────────────┐
            │   TwoStreamFusion (不变)   │
            │   Gated → 256-D fused      │
            └───────────┬───────────────┘
                        │
            ┌───────────▼───────────────┐
            │   10× Heads (不变)         │
            └───────────────────────────┘

Total trainable: ~0.27M (frozen CLIP + trainable head)
Total params:   ~152M (CLIP encoder frozen, only ~0.27M trainable)
```

#### 与原版对比

| 维度 | 原版 (simple_cnn) | CLIP ViT-B/32 |
|------|-------------------|---------------|
| **变动的模块** | `RGBBranch.backbone` | 替换为 CLIP Visual Encoder |
| **特征维度变化** | 256-D 直出 | 512-D → FC→ 256-D |
| **可训练参数** | 0.31M | ~(512×256) ≈ 0.13M |
| **总参数(含frozen)** | 0.31M | 152M (frozen) + 0.13M |
| **预训练数据** | ❌ 无 | ✅ 400M 图文对 (WebImageText) |
| **训练策略** | from scratch | frozen CLIP + trainable head |
| **可选增强** | — | ★ 文本引导: 用属性名称 text embedding 与视觉特征做 cross-attention |
| **全局分支** | 不变 | 不变 |
| **融合模块** | 不变 | 不变 |
| **heads** | 不变 | 不变 |

**设计动机**: CLIP 通过 400M 图文对预训练，其视觉编码器具备丰富的语义理解能力（如"白皙""红润"等肤色属性在 CLIP 语义空间中已有表达）。如果有 text-guided 增强（可选），可将10个属性词的 text embedding 与视觉特征做对比/交叉注意，实现零样本语义对齐。如果 CLIP frozen 效果优于 simple_cnn，说明语义级预训练特征对肤色印象预测有帮助；如果差于 simple_cnn，说明该任务更依赖低层肤色色度信息而非高层语义。

---

### 修改 ④ SE / Cross-Attention 融合模块

#### 架构图

```
┌─────────────────────────────────────────────────────────────┐
│         STIM-CNN + Enhanced Fusion (SE / Cross-Attn)        │
├───────────────────────────┬─────────────────────────────────┤
│   Face Stream (人脸分支)   │   Global Stream (全局分支)       │
│                           │                                 │
│  SimpleCNN (不变)         │  SimpleCNN (不变)                │
│  → 256-D feature          │  → 256-D feature                │
└───────────┬───────────────┴───────────┬─────────────────────┘
            │                           │
            └───────────┬───────────────┘
                        │
            ┌───────────▼─────────────────────────────────────┐
            │         ★ 替换: 增强融合模块 ★                    │
            │                                                 │
            │  ┌─────────────────────────────────────────┐    │
            │  │ Option A: SE-Gated Fusion               │    │
            │  │                                         │    │
            │  │  f (256-D)    g (256-D)                 │    │
            │  │     │             │                      │    │
            │  │     └──►concat(512)◄──┘                  │    │
            │  │              │                           │    │
            │  │    ┌─────────▼─────────┐                 │    │
            │  │    │  SE Block:        │                 │    │
            │  │    │  FC(512→64)→ReLU  │                 │    │
            │  │    │  →FC(64→512)→Sigm │                 │    │
            │  │    │  → channel-wise   │                 │    │
            │  │    │    recalibration   │                 │    │
            │  │    └─────────┬─────────┘                 │    │
            │  │              │                           │    │
            │  │    recalibrated concat(512)              │    │
            │  │              │                           │    │
            │  │    ┌─────────▼─────────┐                 │    │
            │  │    │ Gate: FC(512→2)   │                 │    │
            │  │    │ +Softmax →[w_f,w_g]                │    │
            │  │    └─────────┬─────────┘                 │    │
            │  │              │                           │    │
            │  │   w_f×f + w_g×g → FC→BN→ReLU→256-D     │    │
            │  └─────────────────────────────────────────┘    │
            │                                                 │
            │  ┌─────────────────────────────────────────┐    │
            │  │ Option B: Cross-Attention Fusion        │    │
            │  │                                         │    │
            │  │  f (256-D)         g (256-D)            │    │
            │  │     │                  │                 │    │
            │  │     │  ┌───────────────▼──────────┐     │    │
            │  │     │  │ Cross-Attn (f→g):        │     │    │
            │  │     │  │ Q=f·Wq, K=g·Wk, V=g·Wv  │     │    │
            │  │     │  │ attn = softmax(QKᵀ/√d)  │     │    │
            │  │     │  │ f' = attn · V           │     │    │
            │  │     │  └───────────┬──────────────┘     │    │
            │  │     │              │                     │    │
            │  │     │  ┌───────────▼──────────────┐     │    │
            │  │     │  │ Cross-Attn (g→f):        │     │    │
            │  │     │  │ Q=g·Wq, K=f·Wk, V=f·Wv  │     │    │
            │  │     │  │ g' = attn · V            │     │    │
            │  │     │  └───────────┬──────────────┘     │    │
            │  │     │              │                     │    │
            │  │     │  ┌───────────▼──────────┐         │    │
            │  │     │  │ concat(f', g')       │         │    │
            │  │     │  │ FC(512→256)→BN→ReLU │         │    │
            │  │     │  │ → Drop → 256-D       │         │    │
            │  │     │  └──────────────────────┘         │    │
            │  └─────────────────────────────────────────┘    │
            └───────────┬─────────────────────────────────────┘
                        │
                  256-D fused
                        │
            ┌───────────▼───────────────┐
            │   10× Heads (不变)         │
            └───────────────────────────┘

Total params: SE-Gated ~3.4M / Cross-Attn ~3.6M (仅融合模块+0.1-0.3M)
```

#### 与原版对比

| 维度 | 原版 (Gated) | SE-Gated | Cross-Attention |
|------|-------------|----------|-----------------|
| **变动的模块** | `TwoStreamFusion` | `SEGatedFusion` | `CrossAttentionFusion` |
| **融合机制** | concat→MLP gate→加权求和 | +SE channel recalibration 后再 gate | 双向 cross-attention + concat |
| **额外参数** | — | +0.07M (SE block) | +0.20M (2×Cross-Attn) |
| **计算复杂度** | O(d²) | O(d²+bottleneck) ≈ O(d²) | O(d²+d) ≈ O(d²) |
| **人脸/全局分支** | 不变 | 不变 | 不变 |
| **head** | 不变 | 不变 | 不变 |

**设计动机**:
- **SE-Gated**: 在门控融合前增加 squeeze-and-excitation，让网络学会 channel-wise 地重标定融合前的拼接特征——某些通道可能对 face 信息更敏感，另一些对 global 更敏感
- **Cross-Attention**: 让 face 特征显式"查询"global 特征中相关上下文（如场景类型），同时 global 特征也"关注"face 中的肤色线索，实现双向信息交换而非简单加权平均

---

### 4种修改汇总对照

```
                    原版 STIM-CNN V3
                    ┌────────────────────────────────────┐
                    │  Face: SimpleCNN(0.31M)            │
                    │  Global: SimpleCNN(0.31M)          │
                    │  Fusion: Gated(0.33M)              │
                    │  Heads: 10×MLP(0.42M)             │
                    │  Total: 3.29M trainable            │
                    │  r = 0.88                          │
                    └────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
          ▼                   ▼                   ▼
    ┌───────────┐       ┌───────────┐       ┌───────────┐
    │ ①MobileNet│       │②ViT/Swin │       │③ CLIP    │
    │           │       │           │       │           │
    │Face ONLY  │       │Face ONLY  │       │Face ONLY  │
    │ 替换      │       │ 替换      │       │ 替换      │
    │           │       │           │       │           │
    │Small:4.4M │       │ViT-B/16:  │       │CLIP-B/32: │
    │Large:7.1M │       │1.7M★     │       │0.27M★    │
    │           │       │Swin-T:    │       │(frozen)   │
    │           │       │1.7M★     │       │总152M     │
    │           │       │(frozen)   │       │           │
    │Global不变 │       │总86/29M   │       │Global不变 │
    │Fusion不变 │       │Global不变 │       │Fusion不变 │
    │Heads不变  │       │Fusion不变 │       │Heads不变  │
    │           │       │Heads不变  │       │           │
    └───────────┘       └───────────┘       └───────────┘
          │                   │                   │
          └───────────────────┼───────────────────┘
                              │
                              ▼
                    ┌───────────────────┐
                    │ ④ Fusion ONLY     │
                    │   替换            │
                    │                   │
                    │ SE-Gated: +0.07M  │
                    │ CrossAttn: +0.20M │
                    │                   │
                    │ Face不变          │
                    │ Global不变        │
                    │ Heads不变         │
                    └───────────────────┘

★ = trainable params (backbone frozen)
总 = total params including frozen weights
```

### 向后兼容设计

所有新模块通过 `--rgb-backbone` 和 `--ablation-fusion-type` 参数控制：

```
原始架构（默认，不需任何额外参数）:
  --rgb-backbone simple_cnn --global-backbone simple_cnn

① MobileNet:
  --rgb-backbone mobilenet_v3_small  (或 mobilenet_v3_large)

② ViT/Swin:
  --rgb-backbone vit_b_16 --freeze-backbone  (或 swin_t)

③ CLIP:
  --rgb-backbone clip_vit_b32 --freeze-backbone

④ 增强融合 (与 simple_cnn 组合):
  --ablation-fusion-type se_gated  (或 cross_attn)

完全回退:
  去掉所有新增参数即可 → 等同于原始 STIM-CNN V3
```

---

## Phase 1: 7.7–7.10 (4天) — Group A 并行跑

### GPU 分工

| 日期 | inst1: 4080S (:49086) | inst2: 5090 (:24031) | inst3: 5090 (:50680) | inst4: 5090D (:31580) |
|------|----------------------|----------------------|----------------------|------------------------|
| 7.7 | **MobileNetV3-S** face backbone | **ViT-B/16** backbone | **CLIP-ViT-B/32** 特征提取 | **SE-Attention** 融合 |
| 7.8 | MobileNetV3-S 续训/其他race | ViT 续训 | CLIP 续训 | SE融合 续训 |
| 7.9 | **MobileNetV3-L** face backbone | **Swin-T** backbone | 备用 / 重跑 | **Cross-Attention** 融合 |
| 7.10 | MobileNetV3-L 续训 + 推理 | Swin-T 续训 + 推理 | 推理 + 指标汇总 | Cross-Attn 推理 |

### A 组完整实验矩阵

| 编号 | 实验 | face backbone | global backbone | fusion | 训练策略 | race |
|------|------|---------------|-----------------|--------|---------|------|
| A1 | **MobileNetV3-S** | mobilenet_v3_small | simple_cnn | gated | from scratch | SA,CA,AS,AF |
| A2 | **MobileNetV3-L** | mobilenet_v3_large | simple_cnn | gated | from scratch | SA,CA,AS,AF |
| A3 | **ViT-B/16** | vit_b_16 (frozen) | simple_cnn | gated | head-only | SA,CA,AS,AF |
| A4 | **Swin-T** | swin_t (frozen) | simple_cnn | gated | head-only | SA,CA,AS,AF |
| A5 | **CLIP ViT-B/32** | clip_vit_b32 (frozen) | simple_cnn | gated | head-only | SA,CA,AS,AF |
| A6 | **SE融合** | simple_cnn | simple_cnn | se_gated | from scratch | SA,CA,AS,AF |
| A7 | **Cross-Attn融合** | simple_cnn | simple_cnn | cross_attn | from scratch | SA,CA,AS,AF |
| **A8** | **+Statistical Stream** | simple_cnn | simple_cnn | gated | from scratch | SA,CA,AS,AF |

### 训练命令模板

```bash
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output

# A1: MobileNetV3-Small
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone mobilenet_v3_small --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 16 \
    --exp-name ablation_mobilenetv3s_v3
done

# A2: MobileNetV3-Large
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone mobilenet_v3_large --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 16 \
    --exp-name ablation_mobilenetv3l_v3
done

# A3: ViT-B/16 (frozen backbone, 训练 head + fusion + global)
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone vit_b_16 --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 8 \
    --exp-name ablation_vitb16_v3
done

# A4: Swin-T (frozen backbone)
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone swin_t --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 8 \
    --exp-name ablation_swint_v3
done

# A5: CLIP ViT-B/32 (frozen)
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone clip_vit_b32 --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 8 \
    --exp-name ablation_clip_v3
done

# A6: SE-Attention 融合
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone simple_cnn --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 16 \
    --exp-name ablation_se_fusion_v3 --ablation-fusion-type se_gated
done

# A7: Cross-Attention 融合
for RACE in SA CA AS AF; do
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --rgb-backbone simple_cnn --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT --num-workers 4 --batch-size 16 \
    --exp-name ablation_cross_attn_v3 --ablation-fusion-type cross_attn
done

# A8: Statistical Stream (+ scene/portrait metadata as 11-D feature → 128-D → fused)
for RACE in SA CA AS AF; do
  CKPT="$OUT/ablation_stat_stream_v3/predict_p_$RACE/checkpoints/best_model.pth"
  [ -f "$CKPT" ] && echo "SKIP $RACE: exists" && continue
  python predict_p/train.py \
    --model-variant v3 \
    --race $RACE --multi-head --attributes all --nan-handling loss_mask \
    --ablation-stat-stream \
    --rgb-backbone simple_cnn --global-backbone simple_cnn \
    --data-root $DATA --gt-excel $GT \
    --output-root $OUT \
    --exp-name ablation_stat_stream_v3 --num-workers 4 --batch-size 16
done
```

### 推理命令模板

```bash
# 以 A1 为例
for RACE in SA CA AS AF; do
  python predict_p/test_only.py --model-variant v3 \
    --rgb-backbone mobilenet_v3_small --global-backbone simple_cnn \
    --multi-head --attributes all \
    --data-root $DATA --gt-excel $GT --output-root $OUT --num-workers 4 \
    --exp-name ablation_mobilenetv3s_v3 --race $RACE \
    --resume $OUT/ablation_mobilenetv3s_v3/predict_p_$RACE/checkpoints/best_model.pth
done
```

### ⚠️ 风险与应对

| 风险 | 应对 |
|------|------|
| ViT/CLIP batch_size=8 显存不足 | 降为 4, 梯度累积 |
| ViT frozen 效果过差 | 改为最后2层可训 (layer-wise fine-tuning) |
| 某实验明显不行(如 ViT 过拟合) | 砍掉, 保留 4-5 个有效对比即可 |
| 某race ckpt损坏/不收敛 | 重跑该race |

---

## Phase 2: 7.11–7.13 (3天) — Group B: Gao 2024 复现

### Gao 2024 方法核心

- **输入**: raw image + quality score + skin tone label → CNN → context vector F
- **LUT 生成**: ctx → MLP₁(1D LUT L,a,b) + MLP₂(3D LUT RGB)
- **增强流程**: sRGB → CIELAB → 3×1D LUT → CIELAB→sRGB → 3D LUT → output
- **损失**: MSE(enhanced, ground_truth_adjusted)
- **质量引导**: raw + score of adjusted image → enhance → predict 对应 adjusted level

### Deepskin 适配方案

- deepskin 有明确的 "印象属性得分" (0–1)，可作为 quality score
- 每个原图有33个渲染变体，各变体对应不同的印象得分
- 以 "喜好度" 为主 quality score，其余9维为辅

### 工作分解

| 日期 | 任务 | GPU |
|------|------|-----|
| 7.11 | ① 数据转换脚本: deepskin → Gao格式 (raw + adjusted pairs + score) ② 开始训练 | inst2+inst3 |
| 7.12 | 训练4 race (每个 ~400 epochs ~6h) | inst2+inst3 并行 |
| 7.13 | 推理 + Pearson r vs GT / 多score配置对比 / 指标汇总 | inst2+inst3 |

### 输出指标

| 模型 | SA | CA | AS | AF | Avg r |
|------|----|----|----|----|-------|
| GAO2024 (喜好度引导) | ? | ? | ? | ? | ? |
| STIM-CNN V3 | 0.87 | 0.89 | 0.92 | 0.83 | **0.88** |

---

## Phase 3: 7.13–7.14 (2天) — Group C: 新消融实验

基于 A 组结果，选择最佳 backbone + 最佳 fusion 组合，做最终消融：

| 编号 | 内容 | 对比对象 | 目的 |
|------|------|---------|------|
| C1 | **Best backbone + Best fusion** (完整版) | STIM-CNN | 确定有无进一步gain |
| C2 | C1 移除全局分支 | C1 | 验证全局信息在最优配置下是否still必要 |
| C3 | C1 固定fusion为concat | C1 | 验证最优fusion是否超越concat |
| C4 | C1 单输出头 vs 多输出头 | C1 | 验证 multi-task 在最优配置下的增益 |
| C5 | **Best (C1) vs STIM-CNN vs Gao2024** | 三模型最终对比 | 论文核心对比表 |

### 期望产出表格（论文用）

```
表 5-X 不同骨干网络性能对比
┌─────────────────┬────────┬────────┬────────┬────────┬────────┐
│ Backbone        │ 亚洲人 │ 高加索 │ 南亚人 │ 非洲人 │ 平均值 │
├─────────────────┼────────┼────────┼────────┼────────┼────────┤
│ SimpleCNN(ours) │ 0.87   │ 0.89   │ 0.92   │ 0.83   │ 0.88   │
│ MobileNetV3-S   │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
│ MobileNetV3-L   │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
│ ViT-B/16        │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
│ Swin-T          │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
│ CLIP ViT-B/32   │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
│ ResNet50        │ 0.85   │ 0.88   │ 0.91   │ 0.77   │ 0.85   │
└─────────────────┴────────┴────────┴────────┴────────┴────────┘

表 5-Y 不同融合策略性能对比
┌──────────────────────┬────────┬────────┬────────┬────────┬────────┐
│ Fusion               │ 亚洲人 │ 高加索 │ 南亚人 │ 非洲人 │ 平均值 │
├──────────────────────┼────────┼────────┼────────┼────────┼────────┤
│ Gated(ours)          │ 0.87   │ 0.89   │ 0.92   │ 0.83   │ 0.88   │
│ Concat               │ 0.86   │ 0.85   │ 0.91   │ 0.83   │ 0.86   │
│ SE-Gated             │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
│ Cross-Attention      │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │
└──────────────────────┴────────┴────────┴────────┴────────┴────────┘

表 5-Z 最终模型综合对比
┌──────────────────┬────────┬────────┬────────┬────────┬────────┬──────────┐
│ Model            │ 亚洲人 │ 高加索 │ 南亚人 │ 非洲人 │ Avg r  │ 参数量   │
├──────────────────┼────────┼────────┼────────┼────────┼────────┼──────────┤
│ STIM-CNN(ours)   │ 0.87   │ 0.89   │ 0.92   │ 0.83   │ 0.88   │ 3.29M    │
│ Best(C1)         │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │ TBD      │
│ Gao2024          │ TBD    │ TBD    │ TBD    │ TBD    │ TBD    │ TBD      │
│ MANIQA           │ 0.82   │ 0.82   │ 0.75   │ 0.66   │ 0.76   │ 21.4M    │
│ STIM-Conv        │ 0.73   │ 0.79   │ 0.77   │ 0.68   │ 0.74   │ ~50      │
│ 理论最优         │ 0.91   │ 0.94   │ 0.95   │ 0.88   │ 0.92   │ --       │
└──────────────────┴────────┴────────┴────────┴────────┴────────┴──────────┘
```

---

## Phase 4: 7.14–7.15 — 数据汇总

| 日期 | 任务 |
|------|------|
| 7.14 | 汇总所有A+B+C实验的Pearson r表格 / 生成可视化对比图 / 计算参数量+推理速度 |
| 7.15 | 撰写实验分析要点（为什么选当前架构的论证链） / 更新论文第5章数据 |

---

## Phase 5: 7.16–7.29 — 论文写作

| 日期区间 | 任务 |
|----------|------|
| 7.16–7.19 | 重写第5.2节: 网络设计论证 + A组 backbone/fusion 分析 |
| 7.20–7.23 | 新增 Gao 2024 对比分析 + 最终消融讨论 |
| 7.24–7.27 | 全文修改、格式统一、图表替换、中英文摘要更新 |
| 7.28–7.29 | 导师审阅 + 最后一轮修改 |
| **7.30** | **论文提交** |

---

## GPU 使用汇总

| 实例 | Host | GPU | Phase 1 (A) | Phase 2 (B) | Phase 3 (C) |
|------|------|-----|-------------|-------------|-------------|
| inst1 | westc:49086 | RTX 4080S | MobileNet 系列 | — | 消融 C2-C3 |
| inst2 | westd:24031 | RTX 5090 | ViT 系列 | Gao 2024 | 消融 C4-C5 |
| inst3 | westd:50680 | RTX 5090 | CLIP 系列 | Gao 2024 | — |
| inst4 | weste:31580 | RTX 5090D | 注意力融合系列 | — | 消融 C1 |
| inst5 | westc:54448 | vGPU 48GB | 备用 | 备用 | 备用 |

---

## 关键决策点

1. **ViT/CLIP 用 frozen backbone** — 全量微调在这个数据量上会严重过拟合，frozen encoder + trainable head 性价比最高
2. **Gao 2024 只需跑通 + 报 Pearson r** — 不必完整复现论文所有实验，作为 baseline 存在即可
3. **如果某实验明显崩掉可以砍** — 保留 3-4 个有效新对比就能支撑架构选择论证
4. **推理命令在所有训练结束后批量跑** — 用 `test_only.py` 统一出指标

---

*Created: 2026-07-06 | Deadline: 7.15 results / 7.30 submission*
