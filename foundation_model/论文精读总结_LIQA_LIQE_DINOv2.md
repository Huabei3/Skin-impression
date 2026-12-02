# 论文精读总结：LIQA · LIQE · DINOv2

> 整理日期：2026-07-19
> 三篇论文均与人脸/图像质量评估（BIQA/IQA）与自监督表征学习相关，对 deepskin 项目有直接参考价值。

---

## 1. LIQA — Lifelong Blind Image Quality Assessment

| 项目 | 详情 |
|------|------|
| **作者** | Jianzhao Liu, Xin Li, Shukun An, Zhibo Chen（中科大） |
| **发表** | IEEE Transactions on Image Processing (TIP), 2022 |
| **论文** | `LIQA Lifelong Blind Image Quality Assessment.pdf` |
| **代码** | https://github.com/zwx8981/LIQE |

### 1.1 核心问题

传统 BIQA 依赖大量标注数据，遇到 **domain shift**（不同数据集/失真类型）时性能严重退化。UDA 可以跨域迁移，但需要**源数据 + 目标数据共存**——实际中源数据常因隐私/存储原因不可用。

LIQA **首次在 IQA 领域引入 SFUDA（Source-Free Unsupervised Domain Adaptation）**——只需要一个预训练好的源模型 + 无标签目标数据即可。

### 1.2 三个关键洞察

论文基于对 KonIQ-10K 数据集的统计分析：

| 特性 | 含义 |
|------|------|
| **不确定性小** | 评分应围绕均值波动，不应是均匀分布 |
| **跨图像多样化** | 不同图像的评分分布应该互不相同 |
| **接近高斯分布** | 评分分布可用截断高斯函数近似（RMSE=0.0254，优于 Gamma/Weibull） |

### 1.3 方法设计

**① 将 IQA 建模为评分分布预测（非标量回归）**

使用截断高斯分布建模每张图的评分分布，在 C 个离散质量等级上采样，再用 Softmax 输出分布。损失函数：

$$\mathcal{L} = \mathcal{L}_{KL} + \mathcal{L}_{MSE} = \mathbb{E} \left[ -\sum_k q_k \log \hat{q}_k + \|\mu - \hat{\mu}\|^2 \right]$$

**② 三组自监督损失驱动 SFUDA 适应**

在目标域上只优化 DSBN（Domain-Specific BN）的 affine 参数 γ 和 β：

| 损失 | 作用 |
|------|------|
| **Entropy Loss** | 最小化单图预测分布熵 → 更自信的预测 |
| **Diversity Loss** | 最大化 batch 平均预测熵 → 避免所有样本坍塌到同一分布 |
| **Gaussian Regularization** | 约束预测分布趋向高斯 → 与人打分规律一致 |

$$\mathcal{L}_{total} = \frac{1}{T} \sum_\tau \left( \mathcal{L}_{ent}^\tau - \lambda_{div} \mathcal{L}_{div}^\tau + \lambda_{Gau} \mathcal{L}_{Gau}^\tau \right)$$

**③ DSBN 实现 Lifelong Learning**

每个目标域有自己独立的 BN affine 参数 {γ_d, β_d}，冻结特征提取器其余部分。使模型可在多个目标域上**同时或顺序适应**。

### 1.4 实验结果

- **KADID-10K → KonIQ-10K**：SROCC 从 NoAdapt 的 0.6371 提升到 0.7221
- 相比 TENT/SHOT 等通用 SFUDA 方法，LIQA 在 IQA 任务上普遍更优
- 仅优化 BN 参数的轻量化策略使适应效率极高

### 1.5 对 deepskin 的启发

① **评分分布建模**思路与 deepskin 中的人脸美感评估天然契合（GT 也是多人评分，存在评分不确定性）
② SFUDA 方法可用于跨族裔 (CA/AS/SA/AF) 泛化场景
③ DSBN + 仅调 BN 参数的策略非常轻量，适合云端 GPU（4080）实验

---

## 2. LIQE — BIQA via Vision-Language Correspondence（多任务学习视角）

| 项目 | 详情 |
|------|------|
| **作者** | Weixia Zhang, Guangtao Zhai, Ying Wei, Kede Ma |
| **发表** | CVPR 2023 |
| **论文** | `03_Blind Image Quality Assessment via Vision-Language Correspondence A Multitask Learning Perspective.pdf` |
| **代码** | https://github.com/zwx8981/LIQE |

### 2.1 核心问题

> **BIQA 能否从其他视觉任务（如场景分类、失真类型识别）的辅助知识中受益？**

场景分类等高层任务需要**失真不敏感**的特征，而 BIQA 需要**失真敏感**的特征——两者概念上冲突。LIQE 证明多任务学习反而可以互相受益。

### 2.2 方法：LIQE（Language-Image Quality Evaluator）

**三步走框架：**

```
输入图像 → CLIP图像编码器 → 视觉嵌入
                                    ↓ 余弦相似度 → Softmax → 联合概率 p(c,s,d|x)
文本模板 → CLIP文本编码器 → 文本嵌入   ↓
                                    ↓ 边缘化 → p(c|x), p(s|x), p(d|x)
```

**① 文本模板构造**

> "a photo of a(n) **{scene}** with **{distortion}** artifacts, which is of **{quality}** quality"

- 9 种场景 × 11 种失真 × 5 个质量等级 = **495 条文本描述**

**② 视觉-语言对齐**

用 CLIP（ViT-B/32）对多子图（随机裁剪 3~15 个）提取视觉嵌入，计算与 495 个文本嵌入的余弦相似度 → Softmax 得到联合概率。

**③ 自动多任务学习**

- **参数共享**：所有参数全部共享，由端到端优化自动分配容量
- **损失权重自动确定**（Relative Descending Rate 方法）：

$$w_j(t-1) = \frac{\ell_j(t-1)}{\ell_j(t-2)}, \quad \lambda_j(t) = \frac{\exp(w_j(t-1)/\tau_2)}{\sum_i \exp(w_i(t-1)/\tau_2)}$$

三个损失函数：
- **BIQA**：pairwise fidelity loss（基于 Thurstone 模型）
- **场景分类**：多标签 binary fidelity loss
- **失真类型识别**：多类 fidelity loss

### 2.3 实验结果

#### 单数据集表现（KADID-10K）

| 方法 | SRCC | PLCC |
|------|------|------|
| HyperIQA | 0.872 | 0.869 |
| UNIQUE | 0.884 | 0.885 |
| **LIQE** | **0.930** | **0.931** |

在全部 6 个数据集上 LIQE 均达到 top-2 水平。

#### 跨数据集泛化

| 测试集 | LIQE SRCC |
|--------|-----------|
| TID2013 | **0.811** |
| SPAQ | **0.881** |
| PIPAL | **0.478** |

显著优于所有竞争方法。LIQE 还比 UNIQUE 更好地将不同 IQA 数据集的质量标注对齐到统一的感知尺度（SRCC: 0.879 vs 0.851）。

### 2.4 对 deepskin 的启发

① **CLIP 视觉-语言范式**：deepskin 评估涉及"美感"这类高层语义概念，CLIP 的多模态理解天然适配
② **多任务学习**：可同时学习"皮肤美感"+"皮肤属性"（01-10 属性）作为多任务目标
③ **自动损失权重**：LIQE 的自动权重方法可直接应用于 Multi-Head 架构中各属性头的不平衡问题
④ **质量尺度对齐**：CA/AS/SA/AF 四个族裔可能有不同的评分标准，LIQE 的尺度重对齐方法有参考价值

---

## 3. DINOv2 — Learning Robust Visual Features without Supervision

| 项目 | 详情 |
|------|------|
| **作者** | Maxime Oquab, Timothée Darcet, Théo Moutakanni 等（Meta AI） |
| **发表** | 2023 |
| **论文** | `04_DINOv2 Learning Robust Visual Features without Supervision.pdf` |

### 3.1 核心问题

> 能否通过纯自监督学习，训练出一个通用的、高质量视觉 backbone（媲美或超越监督预训练），适用于分类、分割、深度估计等多种下游任务？

### 3.2 自监督是怎样实现的？

DINOv2 属于**判别式自监督学习（Discriminative SSL）**中的**知识蒸馏/师生网络范式**。

核心思想：**对同一张图像做两种不同的数据增强，让学生网络的输出匹配教师网络的输出。教师参数 = 学生参数的指数移动平均（EMA，不参与梯度更新）。**

```
同一张原图
  ├─→ 学生视角: 随机crop（含局部crop + 全局crop）+ 随机mask掉部分patch
  │     └─→ ViT Student → CLS token → DINO Head → p_s
  │     └─→ ViT Student → masked patch tokens → iBOT Head → p_si
  │
  └─→ 教师视角: 仅全局crop（不mask）
        └─→ ViT Teacher → CLS token → DINO Head → centering → p_t
        └─→ ViT Teacher → visible patch tokens → iBOT Head → centering → p_ti
```

$$\mathcal{L}_{DINO} = -\sum p_t \log p_s, \quad \mathcal{L}_{iBOT} = -\sum_i p_{ti} \log p_{si}$$

### 3.3 常见问题辨析

#### Q1：是否所有自监督都需要伪标签？

**❌ 不是**

| 自监督范式 | 是否需要伪标签 | 典型方法 |
|-----------|:---:|---------|
| **对比学习（Contrastive）** | 否 — instance discrimination | SimCLR, MoCo |
| **掩码自编码（MIM/MAE）** | 否 — 重建损失 | MAE, BEiT |
| **师生蒸馏（Teacher-Student）** | **是** — 教师输出为伪标签 | DINO, iBOT, BYOL |
| **聚类（Clustering）** | 是 — 聚类 assignment | SwAV, DeepCluster |

#### Q2：是否所有自监督都需要教师模型？

**❌ 不是**

- **需要教师**：DINO、iBOT、BYOL、MoCo（动量编码器）
- **不需要教师**：SimCLR、MAE、SwAV

教师模型只是某类 SSL 方法的特定设计选择。

#### Q3：教师模型就是用来给标签的吗？

**是的**。教师不参与梯度反向传播，其 softmax 输出 p_t 就是"伪标签"。教师参数 = 学生 EMA，是"过去学生的平滑版本"。

#### Q4：DINO 头 / iBOT 头是什么？

是**两个独立的 MLP 投影头**，分别处理 CLS token 和 Patch tokens：

| 头 | 输入 | Loss |
|---|------|------|
| **DINO Head** (MLP) | CLS token | DINO Loss（交叉熵，图像级） |
| **iBOT Head** (MLP) | Patch tokens | iBOT Loss（交叉熵，像素级） |

#### Q5：教师和学生主干都是 ViT 吗？

**是的**，师生双方都使用 ViT 作为 backbone。区别：
- 教师参数 = 学生参数的 EMA
- 学生处理被 mask 的 patch，教师处理完整全局 crop
- 结构完全对称，仅权重来源不同

### 3.4 CLS → DINO 头 & Patch → iBOT 头的详细解释

#### DINO Loss（图像级全局对齐）

```
Student:  原图 → ViT → CLS token → DINO Head (MLP) → softmax → p_s
Teacher:  原图(另一个crop) → ViT → CLS token → DINO Head (MLP) → softmax + centering → p_t
Loss:     CrossEntropy(p_t, p_s)
```

**含义**：同一张图的不同视角（不同crop），CLS token 输出的全局语义分布应该一致。迫使 CLS token 学到对图像全局内容的理解。

#### iBOT Loss（Patch 级局部对齐）

```
Student:  原图 ⊗ 随机mask → ViT → 被mask掉的patch → iBOT Head → p_si
Teacher:  原图(完整) → ViT → 对应mask位置的patch → iBOT Head → p_ti
Loss:     Σ_i CrossEntropy(p_ti, p_si)
```

**含义**：学生只看到部分图像（部分 patch 被 mask），但要在被 mask 的位置上"猜出"教师的完整信息。迫使每个 patch token 学到局部区域的语义理解。

#### 两个 Loss 配合的价值

| | DINO Loss | iBOT Loss |
|---|:---:|:---:|
| **粒度** | 图像级全局 | 像素/局部级 |
| **监督信号** | 两张图"整体像不像" | 被遮住的部分"猜得对不对" |
| **学到的能力** | 类别级语义（分类、检索） | 稠密表征（分割、深度估计） |

论文 Table 3b：去掉 iBOT 的 MIM 损失，ADE-20K 分割 mIoU **下降近 3%**。

### 3.5 全局表征（CLS token）vs 稠密表征（Patch tokens）

#### ViT 结构回顾

```
输入图像 (224×224×3)
  ↓ Patch Embedding: 切成 14×14=196 个 patch，投影到固定维度
  ↓ 序列最前拼一个可学习的 [CLS] token
序列: [CLS] + [Patch_1] + [Patch_2] + ... + [Patch_196]
  ↓ 送入 N 层 Transformer (Self-Attention 互相看见)
输出: [CLS_out] + [Patch_1_out] + ... + [Patch_196_out]
```

#### CLS Token — 全局图像表征

- 在 Self-Attention 层中 attend 到所有 196 个 patch
- 经过多层 Transformer 后，聚合了整张图的全局语义信息
- 适合：分类、检索、属性预测

类比：**"这是一张城市街景照片，黄昏时分，有车、建筑、行人，整体色调偏暖"**

#### 全部 Patch Tokens — 稠密像素级表征

- 每个 Patch token 对应图像中一个局部区域（14×14 像素）
- 所有 Patch token 合起来，形成**空间上保留位置信息**的特征图
- 适合：语义分割、深度估计、目标检测

类比：

```
┌──────┬──────┬──────┬──────┐
│ sky  │ sky  │ sky  │ bldg │
├──────┼──────┼──────┼──────┤
│ road │ car  │ road │ tree │
├──────┼──────┼──────┼──────┤
│ road │road  │pedes │ tree │
└──────┴──────┴──────┴──────┘
```

### 3.6 DINOv2 完整训练图景

```
                         ┌──────────────────────────────────────────┐
                         │           同一张原图                     │
                         └──────┬───────────────┬───────────────────┘
                                │               │
                    ┌───────────▼───┐   ┌───────▼───────────┐
                    │ Teacher (EMA) │   │   Student (learn) │
                    │ 完整crop,无mask│   │ 随机crop,随机mask │
                    └───────┬───────┘   └───────┬───────────┘
                            │                   │
                    ┌───────▼───────┐   ┌───────▼───────────┐
                    │     ViT       │   │       ViT         │
                    │  (EMA权重)    │   │   (可学习权重)     │
                    └──┬─────────┬──┘   └──┬────────────┬───┘
                       │         │         │            │
                    CLS token  Patch     CLS token   被mask的
                              tokens                 patch tokens
                       │         │         │            │
                    ┌──▼──┐  ┌──▼──┐  ┌──▼──┐     ┌──▼──┐
                    │DINO │  │iBOT │  │DINO │     │iBOT │
                    │Head │  │Head │  │Head │     │Head │
                    └──┬──┘  └──┬──┘  └──┬──┘     └──┬──┘
                       │         │         │            │
                    p_t      p_ti       p_s         p_si
                       │         │         │            │
                       └────┬────┘         └─────┬──────┘
                            │                    │
                     L_DINO = -Σ p_t log p_s    │
                                                │
                     L_iBOT = -Σ p_ti log p_si ←┘
```

### 3.7 对 deepskin 的启发

① DINOv2 可作为 deepskin 的预训练 backbone（ViT 结构），提供强泛化的视觉特征
② CLS token → DINO Head 的**图像级评估**思路，可用于人脸美感评分
③ Patch tokens → iBOT Head 的**像素级评估**思路，可用于皮肤属性（肤色、纹理等）的空间定位
④ EMA 教师 + 无标签自蒸馏的思路，为半监督/无监督皮肤美学评估提供了基础框架

---

## 三篇论文核心对比

| 维度 | LIQA | LIQE | DINOv2 |
|------|------|------|------|
| **核心问题** | 无源域适应的跨域泛化 | 多任务辅助知识迁移 | 无监督通用视觉表征学习 |
| **关键创新** | SFUDA + 高斯评分分布 + DSBN | CLIP 视觉-语言对齐 + 自动多任务学习 | 师生蒸馏 + 双损失(DINO+iBOT) + 大规模数据 |
| **监督类型** | 源域监督 + 目标域无监督 | 多任务监督 | **完全自监督（0 标注）** |
| **技术路线** | 冻结backbone，只调BN | 微调CLIP全部参数 | ViT 师生EMA + MIM |
| **对 deepskin 启发** | 跨族裔域适应、轻量调参 | 多属性联合学习、CLIP迁移 | 预训练backbone、全局+局部对齐 |
| **发表** | TIP 2022 | CVPR 2023 | arXiv 2023 |
