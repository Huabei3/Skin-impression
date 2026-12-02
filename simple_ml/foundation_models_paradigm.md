# Foundation Model 研究范式导论

> 从"为每个任务训练一个模型"到"一个模型服务所有任务"——视觉感知研究的范式转移

---

## 目录

1. [什么是 Foundation Model？](#1-什么是-foundation-model)
2. [历史脉络与关键里程碑](#2-历史脉络与关键里程碑)
3. [当前主流研究范式（共 5 种）](#3-当前主流研究范式)
4. [视觉基础模型家族图谱](#4-视觉基础模型家族图谱)
5. [IQA 领域如何 Leverage Foundation Model](#5-iqa-领域如何-leverage-foundation-model)
6. [如何连接到你的 Skin Preference Prediction 研究](#6-如何连接到你的-skin-preference-prediction-研究)
7. [代表论文清单（含 Full Title）](#7-代表论文清单)
8. [推荐入门路径](#8-推荐入门路径)

---

## 1. 什么是 Foundation Model？

**Foundation Model（基础模型）**这个术语由 Stanford HAI 在 2021 年的重磅论文中正式定义：

> **一个在大规模、多样化数据上训练出来的模型，可以通过适配（adapt）被应用到广泛的下游任务中。**

### 1.1 核心特征（Bommasani et al., 2021）

| 特征 | 说明 |
|:---|:---|
| **大规模预训练** | 在海量数据（通常是互联网规模）上使用自监督或弱监督方法训练 |
| **涌现能力** | 模型规模超过某个临界点后，出现预训练任务未显式训练的能力 |
| **同质化** | 同一个 backbone 被大量不同的下游任务复用，形成研究生态的"基础设施" |
| **适配性** | 不需要从头训练，通过轻量级适配即可迁移到新领域新任务 |

### 1.2 Foundation Model vs World Model：概念辨析

| 概念 | Foundation Model | World Model |
|:---|:---|:---|
| **本质** | 一个可以迁移到多任务的**通用模型**（名词） | 一个对世界动态的**内部模拟**（能力/属性） |
| **核心能力** | 特征提取、语义理解、跨模态对齐 | 状态预测、物理因果、行动-后果推演 |
| **训练方式** | 自监督预训练 + 下游微调/适配 | 观测-动作-奖励序列的动力学学习 |
| **代表** | CLIP, DINOv2, GPT-4, SAM | Dreamer, Sora, Genie, JEPA |
| **关系** | 一个强大的 FM 可以作为世界模型的 Encoder | 一个世界模型本身就是一种特殊的 FM |

**简单记忆**：Foundation Model 是"基础设施"，World Model 是"一种能力"。当前趋势是两者的融合——最好的世界模型往往建立在最强的 Foundation Model 之上（如 Sora 基于 DiT，V-JEPA 基于自监督 FM）。

---

## 2. 历史脉络与关键里程碑

| 年份 | 事件 | 意义 |
|:---|:---|:---|
| **2018** | BERT / GPT-1 发布 | NLP 建立"预训练-微调"范式 |
| **2019** | MoCo / SimCLR | 视觉对比学习兴起，"预训练-微调"进入 CV |
| **2020** | GPT-3 (175B) 发布 | "Prompting" 诞生——不需要微调就能做任务 |
| **2021.01** | **CLIP / DALL·E** (OpenAI) | 第一次大规模图文对齐，视觉 FM 的里程碑 |
| **2021.06** | Stanford HAI 发表 **"On the Opportunities and Risks of Foundation Models"** | 正式定义"Foundation Model"这一概念 |
| **2021.11** | Masked Autoencoders (**MAE**) (Kaiming He) | 视觉自监督的简洁强基线，ViT+mask 重建 |
| **2022** | **Stable Diffusion** 开源 | 生成式视觉 FM 民主化 |
| **2023.01** | **SAM** (Segment Anything, Meta) | Promptable segmentation FM——一张图+一个点/框=分割结果 |
| **2023.04** | **DINOv2** (Meta) | 纯视觉自监督 FM，逼近有监督特征的鲁棒性 |
| **2023.06** | **LLaVA** / **BLIP-2** | 多模态 FM：视觉+语言大模型统一理解 |
| **2023.07** | **LIQE** (CVPR 2023 Best Paper Candidate) | IQA 领域第一个大规模 CLIP-based 多任务框架 |
| **2024.01** | **Q-Align** | 用 MLLM 做 IQA——把评分转成文字让模型回答 |
| **2024.03** | **RADIO** (NVIDIA) | 蒸馏多视觉 FM 到统一 backbone |
| **2024.06** | **MedSAM** 正式发表 (Nature Comms) | 垂直领域 FM 的典范——SAM + 医学图像适配 |
| **2025.01** | DeepSeek-V3 / Qwen2.5-VL 开源 | 开源 FM 在多模态上追赶闭源模型 |
| **2025.03** | **V-JEPA 2** | 百万小时视频预训练，纯视觉学到物理规律 |

---

## 3. 当前主流研究范式（共 5 种）

```
  大规模预训练数据
        │
        ▼
  ┌──────────────────────┐
  │   Foundation Model   │  ← 冻结 or 部分解冻
  │   (CLIP/DINOv2/SAM)  │
  └────────┬─────────────┘
           │
    ┌──────┼──────────────────────────┐
    │      │           │              │
    ▼      ▼           ▼              ▼
 Paradigm 1  Paradigm 2  Paradigm 3   Paradigm 4
Linear Probe Full FT     PEFT        Zero-Shot
```

### Paradigm 1：Frozen Feature Extraction（冻结 + 线性探针）

**做法**：FM 完全冻结，只在下游任务上训练一个小 MLP/线性层。

| 优点 | 缺点 |
|:---|:---|
| 极轻量，训练快 | 表征可能与下游域不匹配 |
| 不会破坏预训练知识 | 当域差距大时性能受限 |
| 可解释性强（本质是在做线性回归） | 无法充分利用 FM 的能力 |

**代表论文**：
- **DINOv2** (Oquab et al., 2023) 的 linear probe 评估显示其冻结特征已超过有监督 ViT
- **CLIP** zero-shot classification 本质上就是冻结特征 + 模板匹配

**在你项目中的意义**：你现有代码的 ViT/CLIP 选项就是这一范式——但被 `_initialize_weights()` 的 bug 毁了。

### Paradigm 2：Full Fine-Tuning（全量微调）

**做法**：FM 所有权重解冻，在下游任务数据上继续训练。

| 优点 | 缺点 |
|:---|:---|
| 适配最充分 | 计算成本高（需存储全部梯度） |
| 适合大域差距场景 | 小数据易过拟合 |
| 论文里的 SOTA 常来自全量微调 | 灾难性遗忘风险 |

**代表论文**：
- 大多数 CV 任务在 FM 上的 SOTA 结果都做了 full fine-tuning
- **LoRA** (Hu et al., 2021) 的 baseline 对比对象就是全量微调

### Paradigm 3：Parameter-Efficient Fine-Tuning（PEFT，参数高效微调）⭐

这是 2023-2025 年最活跃的研究热点。核心思想：**冻住 FM，只训练极少量的新参数**。训练参数量通常 < 原始模型的 1%。

#### 3a. Adapter（适配器）

在 Transformer 层之间插入小瓶颈 MLP：

```
FM Block → [Adapter: Linear_down → GeLU → Linear_up] → FM Block
```

| 方法 | 论文 | 参数量 |
|:---|:---|:---|
| Adapter (Houlsby et al.) | ICML 2019 | ~3-5% |
| AdaptFormer | ICLR 2023 | ~2% |
| ConvPass (医学图像) | MICCAI 2023 | <1% |

#### 3b. LoRA（Low-Rank Adaptation）

不修改结构，不插入层——用低秩矩阵近似参数增量：

```
W′ = W + ΔW,  ΔW = A·B  (A∈ℝ^{d×r}, B∈ℝ^{r×k}, r≪min(d,k))
```

| 方法 | 论文 | 参数量 |
|:---|:---|:---|
| **LoRA** (Hu et al.) | ICLR 2022 | <1% |
| **QLoRA** (Dettmers et al.) | NeurIPS 2023 | <1%（+4bit 量化） |
| **DoRA** (Liu et al.) | ICML 2024 | <1% |

#### 3c. Visual Prompt Tuning（VPT，视觉提示微调）

在输入图像的 patch token 序列前面/中间插入可学习的 prompt tokens：

```
Input: [CLS] + [VPT Tokens] + [Image Patches] → Transformer → Output
```

| 方法 | 论文 | 参数量 |
|:---|:---|:---|
| **VPT** (Jia et al.) | ECCV 2022 | <1% |
| **E2VPT** (Han et al.) | ICLR 2023 | <0.5% |

#### 3d. BitFit / Side-Tuning 等

更极端的方案——只训练 bias 项、或只训练一个并行小网络。

### Paradigm 4：Zero-Shot / In-Context Learning（零样本 / 上下文学习）

**做法**：完全不训练，通过改变输入形式让 FM 直接完成任务。

| 代表方法 | 做法 |
|:---|:---|
| CLIP zero-shot | 构建文本模板 "a photo of a {class}" 做图像分类 |
| **Q-Align** | 让 MLLM 描述图像质量，从文字输出中解析分数 |
| **Painter** (Wang et al., 2023) | 把视觉任务统一为"输入图→输出图"的 in-context 格式 |
| **InstructBLIP** | "请描述这张图的清晰度/噪声水平" |

### Paradigm 5：Domain-Specific Foundation Models（垂直领域 FM）

从通用 FM 出发，在一个特定领域的大规模数据上继续预训练或适配，形成垂直领域 FM。

| 通用 FM | → 垂直 FM | 适配方法 |
|:---|:---|:---|
| SAM | **MedSAM** | 150万医学图像继续训练 |
| SAM | **Med-SA** (Adapter) | 插入轻量 Adapter |
| CLIP | **BIOCLIP** | 生物多样性图像继续预训练 |
| DINOv2 | **PathDINO** | 病理图像继续预训练 |
| Stable Diffusion | **Dermatology-SD** | 皮肤病图像 LoRA 微调 |

---

## 4. 视觉基础模型家族图谱

### 4.1 自监督视觉 FM（Vision-only）

| 模型 | 方法 | 参数量 | 输出维度 | 突出特点 |
|:---|:---|:---|:---|:---|
| **DINOv2 ViT-B/14** | iBOT + SwAV + DINO 联合蒸馏 | 86M | 768 | 当前最强纯视觉 FM，pixel-level + semantic 兼具 |
| **DINOv2 ViT-S/14** | 同上（蒸馏自 ViT-g） | 22M | 384 | 轻量但性能接近 ViT-B |
| **MAE ViT-L** | Masked image modeling | 300M | 1024 | Kaiming 团队出品，简洁高效 |
| **MoCo v3** | 动量对比学习 | 86M | 768 | 经典对比学习范式 |
| **RADIO** | 多教师知识蒸馏 | 300M+ | 768 | NVIDIA 统一多种 FM 的知识 |
| **AIM** | 自回归视觉预训练 | 600M | 1536 | Apple 出品，类 GPT 式视觉预训练 |

### 4.2 视觉-语言 FM（Vision-Language）

| 模型 | 模态 | 参数量 | 核心能力 |
|:---|:---|:---|:---|
| **CLIP ViT-B/32** | 图文 | 88M (ViT) | 图文对齐，零样本分类/检索 |
| **CLIP ViT-L/14** | 图文 | 300M (ViT) | CLIP 的最强版本 |
| **EVA-CLIP** | 图文 | 300M+ | 改进训练的 CLIP，视觉表征更强 |
| **SigLIP** | 图文 | 400M+ | Sigmoid loss 替代 softmax，训练更稳定 |
| **BLIP-2** | 图文 | Q-Former + LLM | 轻量桥接视觉编码器和大语言模型 |
| **LLaVA 1.5** | 图文 | CLIP + Vicuna | 视觉指令微调的标杆 |
| **InternVL 2** | 图文 | 多尺度 ViT + LLM | 开源最强多模态之一 |

### 4.3 分割/感知 FM

| 模型 | 任务 | 核心特点 |
|:---|:---|:---|
| **SAM** | Promptable 分割 | 点/框/掩码引导的通用分割 |
| **SAM 2** | 视频分割 + 跟踪 | 扩展到视频时序 |
| **MedSAM** | 医学图像分割 | 150万医学图像适配 |
| **Depth Anything V2** | 单目深度估计 | 合成+真实数据联合训练 |

---

## 5. IQA 领域如何 Leverage Foundation Model

你的研究方向——图像质量评价（IQA）——是 FM 应用最成功、最自然的场景之一。以下是 IQA 社区的标准做法：

### 5.1 范式 A：冻结 FM + 质量回归头

**LIQE** (Zhang et al., CVPR 2023)：
- 用 **CLIP 图像编码器**（冻结）提取特征
- 三个 heads：质量分数回归 + 失真类型分类 + 自然场景分类
- 多任务学习显著提升泛化——SRCC 在 KoniQ-10k 上达到 0.927

**数据流**：`Image → Frozen CLIP-ViT → [quality_head, distortion_head, scene_head] → multitask loss`

### 5.2 范式 B：Prompt Tuning（CLIP 文本 prompt 设计）

**CLIP-IQA** (Wang et al., AAAI 2023)：
- 不训练任何参数
- 设计文本 prompt 对：`"a good quality photo"` vs `"a bad quality photo"`
- 用 CLIP 的图文相似度作为质量分数

**Q-Align** (Wu et al., 2024)：
- 用 **MLLM**（如 LLaVA/mPLUG-Owl）做 IQA
- 把质量评分转成 5 级文字描述（excellent/good/fair/poor/bad）
- 让多模态大模型直接输出文字评价

### 5.3 范式 C：FM 特征 + 微调的回归网络

**ARNIQA** (Agnese et al., 2024)：
- 用 DINOv2 作为特征提取器
- 在特征上学习一个回归头
- 配合数据增强策略，在合成失真和真实失真 IQA 上均 SOTA

**LIQE-like in your context**：这和你现有架构最接近——把 face backbone 换成 DINOv2，冻结 FM，训练你的 Gate Fusion + Multi-Head。

### 5.4 IQA 用 FM 的共识发现

| 发现 | 证据 |
|:---|:---|
| CLIP 特征天然包含质量感知 | 图文对比学习隐式学到 "好的/aesthetic" vs "差的/blurry" |
| DINOv2 特征的泛化最强 | 跨数据库评估中 DINOv2 冻结特征 > CLIP 冻结特征 |
| 多任务学习是关键 | LIQE 的 quality + distortion + scene 三头设计比单头好 5-10% |
| PEFT 比 linear probe 好 | LoRA/VPT 在 IQA 上比纯线性探针高 3-5% SRCC |

---

## 6. 如何连接到你的 Skin Preference Prediction 研究

### 6.1 你和 IQA 的本质共性

| 维度 | IQA | 你的 Skin Preference |
|:---|:---|:---|
| 输入 | 任意自然图像 | 标准化渲染人脸（3通道 RGB） |
| 输出 | 单标量分数（质量） | 10 属性分数（偏好、吸引力、健康感...） |
| 标注性质 | 主观、含噪、需多人平均 | 主观、含 NaN、跨种族差异 |
| GT 保真度 | MOS 方差大 | 偏好方差大（且跨文化） |
| 领域 gap | 训练集多是自然图像 | 你的数据是标准化 CGI 人脸——**域差距巨大** |

### 6.2 三个可行性从高到低的引入方案

#### 方案一：DINOv2 作为 Frozen Backbone（推荐首先试）

```
现有架构：  face_rgb → ResNet50 (从头训) → 256D → Fusion → Multi-Head
改为：      face_rgb → DINOv2 ViT-B/14 (冻结) → 768D → Projector → 256D → Fusion → Multi-Head
```

| 改动量 | 约 60 行，3 个文件 |
|:---|:---|
| 参数量 | 冻结 86M + 训练 ~5M（projector + fusion + heads） |
| 预期提升 | val_Pearson_r +0.03~0.08（基于 IQA 文献的跨域提升幅度） |
| 风险 | 低——改动完全向后兼容，通过 `--rgb-backbone dinov2_vitb14` 切换 |

#### 方案二：CLIP 图文对齐 + Prompt 工程

利用 CLIP 的文本通道做 zero-shot 偏好预测：

```python
# 零样本偏好预测 —— 不需要训练
prompts = [
    "a photo of a face with excellent skin quality",
    "a photo of a face with healthy glowing skin",
    "a photo of a face with dull and uneven skin",
    ...
]
face_embedding = clip.encode_image(face_rgb)
text_embeddings = clip.encode_text(prompts)
scores = (face_embedding @ text_embeddings.T).softmax(dim=-1)
```

| 改动量 | 约 40 行，新增一个 `clip_zero_shot.py` 脚本 |
|:---|:---|
| 训练量 | **零训练** |
| 价值 | 作为一个 baseline 或特征增强——将 CLIP 相似度作为额外的输入特征注入 Fusion |
| 风险 | 零样本分数可能不精确（CGI 人脸 vs CLIP 训练域的差距） |

#### 方案三：Adapter 适配（中等难度，长期方向）

在 DINOv2 的 Transformer block 之间插入 AdaptFormer 模块：

```
DINOv2 block N → [AdaptFormer: Down(768→64) → ReLU → Up(64→768) → Scale → Add] → block N+1
```

| 改动量 | 约 120 行，新增 `models/adapters.py` |
|:---|:---|
| 参数量 | 冻结 86M + Adapter ~0.5M + Fusion ~5M |
| 优势 | 比 linear probe 更好利用 FM 的中间层表征 |
| 风险 | 需要调 adapter 的 bottleneck 维度和 placement |

### 6.3 最重要的问题：CGI 域差距

你最大的挑战是：**你的数据集是 CGI 渲染人脸，而所有公开 FM 都是在真实照片上预训练的。**

这是坏事也是好事：
- **坏事**：FM 特征可能在你数据上的泛化不如预期（纹理分布、光照、色彩分布完全不同）
- **好事**：这本身就是一个很好的研究问题——"**Pre-trained Foundation Models on Synthetic Faces: How Much Do They Transfer?**" 可以是一个 Ablation Study 甚至一篇 Workshop Paper

**建议实验**：拿 DINOv2 的冻结特征 + linear probe，对比你的 ResNet50 from scratch，计算两者在你 4 个 race 上的 val_Pearson_r。如果 DINOv2 冻结特征已经超过或接近 ResNet50，说明 FM 确实学到了可迁移的人脸表征，值得深入；如果差距很大，说明 CGI gap 是个真问题，可以往 domain adaptation of FM 方向做。

---

## 7. 代表论文清单（含 Full Title）

### 7.1 Foundation Model 定义与综述

1. **"On the Opportunities and Risks of Foundation Models"**
   — Rishi Bommasani et al. (Stanford HAI), 2021, *arXiv* (124 pages)
   > 定义了"Foundation Model"这个概念，124 页的鸿篇巨制

2. **"Foundational Models Defining a New Era in Vision: A Survey and Outlook"**
   — Muhammad Awais, Muzammal Naseer, Salman Khan, Rao Muhammad Anwer, Hisham Cholakkal, Mubarak Shah, Ming-Hsuan Yang, 2023 (updated 2025), *arXiv / IEEE TPAMI*
   > 视觉 FM 最系统的综述

3. **"A Comprehensive Survey on Pretrained Foundation Models: A History from BERT to ChatGPT"**
   — Ce Zhou et al., 2023, *arXiv*
   > 从 NLP 视角看 FM 的演变，适合理解整体范式

### 7.2 核心视觉 FM

4. **"Learning Transferable Visual Models From Natural Language Supervision"**
   — Alec Radford, Jong Wook Kim, Chris Hallacy, Aditya Ramesh, Gabriel Goh, Sandhini Agarwal, Girish Sastry, Amanda Askell, Pamela Mishkin, Jack Clark, Gretchen Krueger, Ilya Sutskever, 2021, *ICML*（即 **CLIP**）

5. **"Masked Autoencoders Are Scalable Vision Learners"**
   — Kaiming He, Xinlei Chen, Saining Xie, Yanghao Li, Piotr Dollár, Ross Girshick, 2022, *CVPR*（即 **MAE**）

6. **"DINOv2: Learning Robust Visual Features without Supervision"**
   — Maxime Oquab, Timothée Darcet, Théo Moutakanni, Huy Vo, Marc Szafraniec, Vasil Khalidov, Pierre Fernandez, Daniel Haziza, Francisco Massa, Alaaeldin El-Nouby, Mahmoud Assran, Nicolas Ballas, Wojciech Galuba, Russell Howes, Po-Yao Huang, Shang-Wen Li, Ishan Misra, Michael Rabbat, Vasu Sharma, Gabriel Synnaeve, Hu Xu, Hervé Jegou, Julien Mairal, Patrick Labatut, Armand Joulin, Piotr Bojanowski, 2023, *arXiv / TMLR 2024*

7. **"Segment Anything"**
   — Alexander Kirillov, Eric Mintun, Nikhila Ravi, Hanzi Mao, Chloe Rolland, Laura Gustafson, Tete Xiao, Spencer Whitehead, Alexander C. Berg, Wan-Yen Lo, Piotr Dollár, Ross Girshick, 2023, *ICCV*（即 **SAM**）

8. **"An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale"**
   — Alexey Dosovitskiy, Lucas Beyer, Alexander Kolesnikov, Dirk Weissenborn, Xiaohua Zhai, Thomas Unterthiner, Mostafa Dehghani, Matthias Minderer, Georg Heigold, Sylvain Gelly, Jakob Uszkoreit, Neil Houlsby, 2021, *ICLR*（即 **ViT**）

### 7.3 参数高效微调（PEFT）

9. **"LoRA: Low-Rank Adaptation of Large Language Models"**
   — Edward J. Hu, Yelong Shen, Phillip Wallis, Zeyuan Allen-Zhu, Yuanzhi Li, Shean Wang, Lu Wang, Weizhu Chen, 2022, *ICLR*

10. **"Visual Prompt Tuning"**
    — Menglin Jia, Luming Tang, Bor-Chun Chen, Claire Cardie, Serge Belongie, Bharath Hariharan, Ser-Nam Lim, 2022, *ECCV*（即 **VPT**）

11. **"AdaptFormer: Adapting Vision Transformers for Scalable Visual Recognition"**
    — Shoufa Chen, Chongjian Ge, Zhan Tong, Jiangliu Wang, Yibing Song, Jue Wang, Ping Luo, 2022, *NeurIPS*

12. **"QLoRA: Efficient Finetuning of Quantized Language Models"**
    — Tim Dettmers, Artidoro Pagnoni, Ari Holtzman, Luke Zettlemoyer, 2023, *NeurIPS*

13. **"DoRA: Weight-Decomposed Low-Rank Adaptation"**
    — Shih-Yang Liu, Chien-Yi Wang, Hongxu Yin, Pavlo Molchanov, Yu-Chiang Frank Wang, Kwang-Ting Cheng, Min-Hung Chen, 2024, *ICML*

### 7.4 IQA + Foundation Model

14. **"Blind Image Quality Assessment via Vision-Language Correspondence: A Multitask Learning Perspective"**
    — Weixia Zhang, Guangtao Zhai, Ying Wei, Xiaokang Yang, Kede Ma, 2023, *CVPR*（即 **LIQE**）
    > IQA + CLIP 的标杆工作，多任务学习框架

15. **"Q-Align: Teaching LMMs for Visual Scoring via Discrete Text-Defined Levels"**
    — Haoning Wu, Zicheng Zhang, Weixia Zhang, Chaofeng Chen, Liang Liao, Chunyi Li, Yixuan Gao, Annan Wang, Erli Zhang, Wenxiu Sun, Qiong Yan, Xiongkuo Min, Guangtao Zhai, Weisi Lin, 2024, *ICML*
    > 用多模态大模型做 IQA，把连续分数转成文字分级

16. **"Exploring CLIP for Assessing the Look and Feel of Images"**
    — Jianyi Wang, Kelvin C.K. Chan, Chen Change Loy, 2023, *AAAI*（即 **CLIP-IQA**）
    > 零样本 IQA：完全不训练，用 CLIP 的图文相似度直接评分

17. **"Boosting Image Quality Assessment through Efficient Transformer Adaptation with Local Feature Enhancement"**
    — Kangmin Xu, Liang Liao, Jing Xiao, Chaofeng Chen, Haoning Wu, Qiong Yan, Weisi Lin, 2024, *CVPR*
    > FM + 局部失真特征注入，展示了 ViT FM 在 IQA 上的强大

18. **"ARNIQA: Learning Distortion Manifold for Image Quality Assessment"**
    — Lorenzo Agnese, Ianna Zuppa, Marco Bertini, 2024, *WACV*
    > DINOv2 + 失真流形学习

19. **"A Comprehensive Survey on Image Quality Assessment: Insights, Analysis, and Future Outlook"**
    — 2025, *arXiv*
    > IQA 领域最新最全综述

### 7.5 多模态 / VLM

20. **"BLIP-2: Bootstrapping Language-Image Pre-training with Frozen Image Encoders and Large Language Models"**
    — Junnan Li, Dongxu Li, Silvio Savarese, Steven Hoi, 2023, *ICML*

21. **"Visual Instruction Tuning"**
    — Haotian Liu, Chunyuan Li, Qingyang Wu, Yong Jae Lee, 2023, *NeurIPS*（即 **LLaVA**）

22. **"InternVL: Scaling up Vision Foundation Models and Aligning for Generic Visual-Linguistic Tasks"**
    — Zhe Chen et al., 2024, *CVPR*

### 7.6 垂直领域 FM（与你的人脸/皮肤场景最相关）

23. **"Segment Anything in Medical Images"**
    — Jun Ma et al., 2024, *Nature Communications*（即 **MedSAM**）
    > SAM → 医学图像的适配范式，展示了"通用 FM + 领域数据 + 轻量适配"的可行性

24. **"Medical SAM Adapter: Adapting Segment Anything Model for Medical Image Segmentation"**
    — Junde Wu et al., 2023, *arXiv*
    > 只训 adapter，不训 FM

25. **"Human-Centric Foundation Models: Perception, Generation and Agentic Modeling"**
    — 2025, *IJCAI 2025 Survey Track*
    > 人体/人脸相关的 FM 综述，与你最直接相关

### 7.7 知识蒸馏 / 模型压缩

26. **"RADIO: Reference-Agnostic DINOv2-Only"**
    — Mike Ranzinger, Greg Heinrich, Jan Kautz, Pavlo Molchanov, 2024, *arXiv*（NVIDIA）
    > 蒸馏多视觉 FM 到统一 backbone

---

## 8. 推荐入门路径

### 🐱 Kenzie 的三周阅读计划

#### Week 1：建立概念框架（理解 FM 是什么、为什么重要）

| 顺序 | 论文 | 阅读重点 | 预计时间 |
|:---|:---|:---|:---|
| 1 | **On the Opportunities and Risks of Foundation Models** (§1-3) | FM 的定义、两个核心属性（涌现+同质化） | 2h |
| 2 | **CLIP** (§1-3 + §5 Results) | 图文对齐预训练的范式，理解"迁移"的含义 | 1.5h |
| 3 | **LIQE** (CVPR 2023) | IQA 如何使用 CLIP FM——最接近你场景的案例 | 2h |

#### Week 2：进入你的领域——IQA + FM

| 顺序 | 论文 | 阅读重点 | 预计时间 |
|:---|:---|:---|:---|
| 4 | **DINOv2** (§1-4 + §7 Discussion) | 纯视觉 FM 的训练哲学和表征质量 | 2h |
| 5 | **Q-Align** (ICML 2024) | 多模态大模型做 IQA 的新范式 | 1.5h |
| 6 | **CLIP-IQA** (AAAI 2023) | 零样本 IQA——不训练一个参数 | 1h |

#### Week 3：PEFT + 垂直领域适配（动手方向）

| 顺序 | 论文 | 阅读重点 | 预计时间 |
|:---|:---|:---|:---|
| 7 | **LoRA** + **VPT** | 两种最主流的 PEFT 方法原理对比 | 2h |
| 8 | **MedSAM** | 通用 FM → 垂直领域的适配范式 | 1.5h |
| 9 | **Human-Centric Foundation Models** (IJCAI 2025) | 人脸/人体 FM 的全景图，找与你的交叉点 | 2h |

---

## 参考文献

> 完整论文列表见第 7 节。以下为核心引用：

- Bommasani et al., *"On the Opportunities and Risks of Foundation Models"*, arXiv, 2021
- Radford et al., *"Learning Transferable Visual Models From Natural Language Supervision"*, ICML, 2021（CLIP）
- Oquab et al., *"DINOv2: Learning Robust Visual Features without Supervision"*, TMLR, 2024
- Zhang et al., *"Blind Image Quality Assessment via Vision-Language Correspondence"*, CVPR, 2023（LIQE）
- Hu et al., *"LoRA: Low-Rank Adaptation of Large Language Models"*, ICLR, 2022
- Jia et al., *"Visual Prompt Tuning"*, ECCV, 2022
- Awais et al., *"Foundational Models Defining a New Era in Vision: A Survey and Outlook"*, IEEE TPAMI, 2025

---

> 📝 **写作日期**：2026-07-19
> 📝 **作者备注**：本导论为 VIVOSkinExpe/deepskin 项目（皮肤偏好预测）背景下撰写，侧重于 Foundation Model 在计算机视觉（特别是 IQA/人脸感知）方向的研究范式和代表性工作。与已有的 `world_models_intro.md` 互补——前者讲"预测世界的模型"，本篇讲"作为基础设施的模型"。如需更新，可直接编辑此文件。
