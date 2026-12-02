# Attention Is All You Need — Transformer 架构详解

> 论文：Vaswani et al., *"Attention Is All You Need"*, NIPS 2017, Google  
> PDF：`Attention Is All You Need.pdf`  
> 阅读日期：2026-07-19

---

## 1. 一句话概述

**完全抛弃 RNN / CNN，仅用 Self-Attention 机制构建的序列到序列模型**。在 WMT 2014 英德翻译上达到 28.4 BLEU（提升 2+），英法翻译上达到 41.8 BLEU，训练速度快 10 倍以上。

---

## 2. 架构总览图

```
                     ┌───────────────────────────────────────┐
                     │          TRANSFORMER 架构              │
                     └───────────────────────────────────────┘
                              INPUT                  OUTPUT
                     "Ich bin ein Student"      "I am a student"
                            │                         ▲
                            ▼                         │
              ┌─────────────────────┐    ┌─────────────────────┐
              │     ENCODER (×6)    │    │    DECODER (×6)     │
              │                     │    │                     │
              │  ┌───────────────┐  │    │  ┌───────────────┐  │
              │  │  Add & Norm   │  │    │  │  Add & Norm   │  │
              │  │       ▲       │  │    │  │       ▲       │  │
              │  │  ┌─────────┐  │  │    │  │  ┌─────────┐  │  │
              │  │  │  FFN    │  │  │    │  │  │  FFN    │  │  │
              │  │  │(2-layer) │  │  │    │  │  │(2-layer) │  │  │
              │  │  └────▲────┘  │  │    │  │  └────▲────┘  │  │
              │  ├───────┤───────┤  │    │  ├───────┤───────┤  │
              │  │  Add & Norm   │  │    │  │  Add & Norm   │  │
              │  │       ▲       │  │    │  │       ▲       │  │
              │  │  ┌─────────┐  │  │    │  │  ┌─────────┐  │  │  ← 第3子层
              │  │  │MultiHead│  │  │    │  │  │MultiHead│  │  │    (Cross-Attn)
              │  │  │Attention│  │  │    │  │  │Attention│◄─┼──┼── Encoder 输出
              │  │  └────▲────┘  │  │    │  │  └────▲────┘  │  │
              │  ├───────┤───────┤  │    │  ├───────┤───────┤  │
              │  │  Add & Norm   │  │    │  │  Add & Norm   │  │
              │  │       ▲       │  │    │  │       ▲       │  │
              │  │  ┌─────────┐  │  │    │  │  ┌─────────┐  │  │  ← 第1子层
              │  │  │MultiHead│  │  │    │  │  │Masked   │  │  │    (Masked Self-Attn)
              │  │  │Attention│  │  │    │  │  │MultiHead│  │  │
              │  │  │(Self)   │  │  │    │  │  │Attention│  │  │
              │  │  └────▲────┘  │  │    │  │  └─────────┘  │  │
              │  └───────┤───────┘  │    │  └───────┤───────┘  │
              │          │          │    │          │          │
              │  Positional Encoding │    │  Positional Encoding │
              │          ▲          │    │          ▲          │
              │     Input Embedding  │    │    Output Embedding │
              └──────────┬──────────┘    └──────────┬──────────┘
                         │                          │
                        INPUT                    OUTPUT
                     (shifted right)
```

### 2.1 Multi-Head Attention 内部结构

```
          Q        K        V           ← 来自上一层的输出
          │        │        │
     ┌────┴──┐┌────┴──┐┌────┴──┐
     │Linear ││Linear ││Linear │         ← W_Q, W_K, W_V 投影
     └───┬───┘└───┬───┘└───┬───┘
         │        │        │
    ┌────┴────────┴────────┴────┐
    │   Scaled Dot-Product      │       ← Attention(Q,K,V), h 个头并行
    │        Attention          │
    └────────────┬──────────────┘
                 │
          ┌──────┴──────┐
          │   Concat    │                ← 拼接 h 个 head 的输出
          └──────┬──────┘
                 │
          ┌──────┴──────┐
          │   Linear    │                ← W_O 投影回 d_model
          └─────────────┘
```

### 2.2 Scaled Dot-Product Attention 内部流程

```
          Q · K^T
    ┌───────────────────┐
    │   MatMul          │  ← Query 和 Key 做矩阵乘法
    └────────┬──────────┘
             │
    ┌────────┴──────────┐
    │   Scale (÷√d_k)   │  ← 除以 √d_k 防止点积过大
    └────────┬──────────┘
             │
    ┌────────┴──────────┐
    │   Mask (opt.)     │  ← Decoder 自注意力时遮掉未来位置
    └────────┬──────────┘
             │
    ┌────────┴──────────┐
    │   Softmax         │  ← 归一化为概率权重
    └────────┬──────────┘
             │
    ┌────────┴──────────┐
    │   MatMul          │  ← 权重 × V = 加权求和
    └────────┬──────────┘
             │
           Output
```

---

## 3. 核心原理逐组件讲解

### 3.1 Attention 的本质 — Q、K、V 是什么？

> **Attention 就是把 Query 和 Key 做匹配，按匹配度对 Value 做加权求和。**

核心公式：

$$\text{Attention}(Q, K, V) = \text{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right) V$$

**直觉类比 — 搜索引擎：**

| 概念 | 搜索引擎 | Transformer |
|------|---------|-------------|
| Query | 你输入的搜索词 | 当前 token "想查什么" |
| Key | 所有网页的标题 | 所有 token "有什么信息" |
| Value | 网页的真实内容 | 所有 token "实际内容" |
| Attention 权重 | 搜索结果排序 | 当前 token 该关注哪些位置 |

**翻译场景下的例子：**
- Query = 要翻译的词 "student" 的 decoder 表征
- Key = 源句 "Ich bin ein Student" 中每个词的 encoder 表征
- Value = 源句每个词的 encoder 表征
- Attention 算出 Q("student") 最关注 K("Student") → V("Student") 的信息被加权取用

### 3.2 为什么叫 "Scaled" Dot-Product Attention？

点积 $QK^T$ 的每个元素是 $d_k$ 个随机变量之和（假设均值 0 方差 1）：

$$\text{Var}(q \cdot k) = d_k$$

当 $d_k = 64$ 时，方差高达 64 → Softmax 会高度集中在最大值上，梯度趋近 0。

**除以 $\sqrt{d_k}$ 将方差压回 1**，梯度传播正常化。

---

### 3.3 Multi-Head Attention — 多角度并行关注

单头注意力的局限：平均池化会丢失不同语义子空间的信号。

**8 个并行注意力头**，每个头用独立的 $W_Q, W_K, W_V$ 从不同子空间投影：

$$\text{MultiHead}(Q,K,V) = \text{Concat}(\text{head}_1, ..., \text{head}_h)W^O$$

$$\text{head}_i = \text{Attention}(QW_i^Q, KW_i^K, VW_i^V)$$

**不同头学到关注不同模式：**

| Head | 可能学到的模式 | 举例 |
|------|--------------|------|
| Head 1 | 相邻词（局部语法） | "the" → 关注后面的名词 |
| Head 2 | 主语-谓语关系 | "I" → 关注 "am" |
| Head 3 | 远距离语义依赖 | "making" → 关注句子开头的 "new laws" |
| Head 4 | 标点/句子边界 | 关注句号、逗号 |
| ... | ... | ... |

论文附录 Figure 3-5 的注意力可视化清晰地展示了这一点。

**参数配置：**

$$h = 8, \quad d_k = d_v = d_{model}/h = 64$$

由于每个 head 维度减小到 1/h，总计算量与单头满维度 attention 相同。

---

### 3.4 Positional Encoding — 位置编码

**问题**：Transformer 没有循环也没有卷积 → 天生不知道 token 的顺序。"A loves B" 和 "B loves A" 对它没有区别。

**方案**：在每个 token 的 embedding 上加上位置信息：

$$PE_{(pos, 2i)} = \sin\left(\frac{pos}{10000^{2i/d_{model}}}\right)$$

$$PE_{(pos, 2i+1)} = \cos\left(\frac{pos}{10000^{2i/d_{model}}}\right)$$

| 参数 | 含义 |
|------|------|
| `pos` | token 在序列中的位置（0, 1, 2, ...） |
| `i` | embedding 向量的维度索引 |
| 偶数维 | 用 sin |
| 奇数维 | 用 cos |
| 波长范围 | $2\pi$ ~ $10000 \cdot 2\pi$ |

**为什么选 sin/cos 而非可学习的位置嵌入？**

- 对于任意固定偏移 $k$，$PE_{pos+k}$ 可表示为 $PE_{pos}$ 的线性函数 → 模型容易学会**相对位置关系**
- 训练时未见过的序列长度也能泛化（可外推）
- 论文 Table 3(E) 证实两者效果几乎相同（BLEU 25.7 vs 25.8）

---

### 3.5 Feed-Forward Network (FFN) — 逐位置非线性变换

每个 token 位置独立地过同一个两层全连接：

$$\text{FFN}(x) = \max(0, xW_1 + b_1)W_2 + b_2$$

```
维度变化: d_model(512) → d_ff(2048) → d_model(512)
```

**角色分工：**
- Attention：负责**token 之间的信息交换**（"谁该关注谁"）
- FFN：负责**每个 token 内部的非线性变换**（"这个 token 现在包含什么信息"）

---

### 3.6 Residual Connection + Layer Normalization

每个子层都包裹在残差连接和层归一化中：

$$\text{Output} = \text{LayerNorm}(x + \text{Sublayer}(x))$$

- **残差连接**（He et al., 2016）：信息可以"跳过"子层直接流到下层，解决深层梯度消失
- **LayerNorm**（Ba et al., 2016）：在 feature 维度归一化，稳定训练、加速收敛

---

### 3.7 Encoder 和 Decoder 的完整数据流

```
Encoder（编码器）：
┌─────────────────────────────────────────────────┐
│ Input: "Ich bin ein Student"                     │
│   ↓                                              │
│ 1. Input Embedding → 每个 token 变成 512 维向量  │
│   ↓                                              │
│ 2. + Positional Encoding → 注入"位置"信息        │
│   ↓                                              │
│ 3. Self-Attention → 每个 token 看到所有其他 token │
│    "ein" 关注 "Student"（德语形容词-名词一致）    │
│   ↓                                              │
│ 4. Add & Norm → 残差连接                        │
│   ↓                                              │
│ 5. FFN → 每个位置做非线性变换                    │
│   ↓                                              │
│ 6. Add & Norm → 残差连接                        │
│   ↓                                              │
│ [重复 3-6，共 6 层]                              │
│   ↓                                              │
│ Output: z_1, z_2, z_3, z_4（上下文感知表征）     │
└─────────────────────────────────────────────────┘

Decoder（解码器）：
┌──────────────────────────────────────────────────┐
│ Input: "<SOS> I am a"（已生成的前缀，自回归）      │
│   ↓                                              │
│ 1. Output Embedding + Positional Encoding        │
│   ↓                                              │
│ 2. Masked Self-Attention                         │
│    "a" 只能看到 "I am a"（不能偷看 future）       │
│   ↓                                              │
│ 3. Add & Norm                                    │
│   ↓                                              │
│ 4. Cross-Attention                               │
│    Q = decoder 当前表征                           │
│    K,V = encoder 全部输出 z_1~z_4                 │
│    → decoder 的每个 token 可以"引用"源句任意位置  │
│   ↓                                              │
│ 5. Add & Norm + FFN + Add & Norm                 │
│   ↓                                              │
│ [重复 2-5，共 6 层]                              │
│   ↓                                              │
│ 6. Linear + Softmax → 下一个 token 的概率分布     │
│    → 输出 "student"                              │
└──────────────────────────────────────────────────┘
```

### 3.8 Decoder 的 Mask 机制

Decoder 的 Self-Attention 中，计算位置 i 的 attention 时，会把位置 j > i 的 attention score 设为 -∞（Softmax 后变成 0），确保：

- 位置 i 的预测只依赖于位置 0~i 的输出
- 保持 autoregressive 性质（保持自回归生成顺序）

```
Mask 示例（n=4）：
        word1  word2  word3  word4
word1: [  ✅    ❌    ❌    ❌  ]    ← word1 只能看到自己
word2: [  ✅    ✅    ❌    ❌  ]       word2 看到 word1, word2
word3: [  ✅    ✅    ✅    ❌  ]       word3 看到 word1, word2, word3
word4: [  ✅    ✅    ✅    ✅  ]       word4 看到全部
```

---

## 4. Self-Attention vs RNN vs CNN — 为什么 Transformer 更优？

论文 Table 1 的对比：

| 层类型 | 每层复杂度 | 最少串行操作 | 最大路径长度 |
|--------|:---:|:---:|:---:|
| **Self-Attention** | $O(n^2 \cdot d)$ | **O(1)** ✅ | **O(1)** ✅ |
| Recurrent (RNN/LSTM) | $O(n \cdot d^2)$ | O(n) ❌ | O(n) ❌ |
| Convolutional | $O(k \cdot n \cdot d^2)$ | O(1) ✅ | $O(\log_k n)$ ⚠️ |

**三大优势：**

1. **并行化**：每个位置不依赖前一个位置的计算结果 → RNN 的 O(n) 串行步骤在这里变成 O(1)
2. **长距离依赖**：任意两个 token 之间只需 1 步 attention（一步直达）→ RNN 需要 n 步
3. **可解释性**：Attention 权重矩阵直接可视化 → 哪个头在关注什么关系一清二楚

**局限**：复杂度 $O(n^2)$ 对超长序列不适合（后续工作如 Sparse Attention、FlashAttention 解决了这个问题）

---

## 5. 关键参数

| 参数 | Base Model (65M) | Big Model (213M) |
|------|:---:|:---:|
| N (Encoder/Decoder 层数) | 6 | 6 |
| $d_{model}$ (embedding 维度) | 512 | 1024 |
| h (Attention Heads) | 8 | 16 |
| $d_k, d_v$ (每个 head 的维度) | 64 | 64 |
| $d_{ff}$ (FFN 内部维度) | 2048 | 4096 |
| Dropout rate | 0.1 | 0.3 |
| 训练数据 | EN-DE (4.5M sentences) | EN-FR (36M sentences) |
| 训练时间 | 12h / 8×P100 GPU | 3.5d / 8×P100 GPU |
| BLEU (WMT 2014) | 27.3 EN-DE / 38.1 EN-FR | **28.4 EN-DE / 41.8 EN-FR** |

---

## 6. 训练细节

### 6.1 学习率调度：Warmup + Inverse Sqrt Decay

$$lrate = d_{model}^{-0.5} \cdot \min(step\_num^{-0.5}, \ step\_num \cdot warmup\_steps^{-1.5})$$

- 前 `warmup_steps=4000` 步：线性升温
- 之后：按 $1/\sqrt{step}$ 衰减

### 6.2 正则化

| 方法 | 配置 | 效果 |
|------|------|------|
| **Residual Dropout** | $P_{drop}=0.1$，每个子层输出上 | 防止过拟合 |
| **Label Smoothing** | $\epsilon_{ls}=0.1$ | 提高 BLEU（模型更 uncertainty-aware，但困惑度略差） |

---

## 7. 消融实验

| 变体 | PPL | BLEU | 结论 |
|------|:---:|:---:|------|
| Base (h=8, d_k=64) | 4.92 | 25.8 | baseline |
| Single head (h=1) | 5.29 | 24.9 | 多头明显更好 (+0.9 BLEU) |
| h=16, d_k=32 | 4.91 | 25.8 | 更多头但维度更小 ≈ 持平 |
| h=32, d_k=16 | 5.01 | 25.4 | 头太多反而退化 |
| d_k=16 (h=8) | 5.16 | 25.1 | key 维度不能太小 |
| Big (d_model=1024) | 4.33 | **26.4** | 大模型显著更好 |
| 可学习位置嵌入 | 4.92 | 25.7 | ≈ sinusoidal，但 sinusoid 可外推 |

---

## 8. 翻译之外：句法分析

Transformer 还在 WSJ 英文句法分析上证明了其泛化能力：

| 方法 | F1 |
|------|:---:|
| 仅 WSJ 训练（40K 句） | 91.3 |
| 半监督（17M 句） | **92.7** |

证明 Transformer **不限于翻译**，是通用的序列到序列建模框架。

---

## 9. 对后续工作的影响

这篇论文是所有现代 Vision Transformer 和 LLM 的基础：

| 后续工作 | 与 Transformer 的关系 |
|---------|----------------------|
| **BERT / GPT** | Encoder-only / Decoder-only 变体 |
| **ViT (Vision Transformer)** | 图像切 patch = token，入 Transformer Encoder |
| **CLIP** | Transformer Encoder 做文本/图像双塔 |
| **DINO / DINOv2** | ViT backbone + 自蒸馏（用 Transformer 做视觉 SSL） |
| **MAE / BEiT** | Transformer + MIM（掩码自编码）自监督 |
| **FlashAttention** | 优化 $O(n^2)$ 复杂度到实际可用 |

**对 deepskin 的启发：**
- Attention 机制天然适合捕捉人脸图像中**不同区域之间的全局依赖**（额头发光 → 面颊暗沉，这些跨区域关系 CNN 需要堆很多层才能捕捉）
- Multi-Head Attention 的多角度关注模式与 deepskin 的 Multi-Head（10 属性）架构理念高度一致
- 位置编码思路可迁移到 patch-level 的空间感知（ViT 就是这样做图像的）

---

## 10. 核心公式速查

| 组件 | 公式 |
|------|------|
| **Scaled Dot-Product Attention** | $\text{Attention}(Q,K,V) = \text{softmax}(\frac{QK^T}{\sqrt{d_k}})V$ |
| **Multi-Head Attention** | $\text{MultiHead}(Q,K,V) = \text{Concat}(\text{head}_1,...,\text{head}_h)W^O$ |
| **单个 head** | $\text{head}_i = \text{Attention}(QW_i^Q, KW_i^K, VW_i^V)$ |
| **FFN** | $\text{FFN}(x) = \max(0, xW_1 + b_1)W_2 + b_2$ |
| **Residual + LN** | $\text{Output} = \text{LayerNorm}(x + \text{Sublayer}(x))$ |
| **Positional Encoding** | $PE_{(pos,2i)} = \sin(pos/10000^{2i/d_{model}})$ |
|  | $PE_{(pos,2i+1)} = \cos(pos/10000^{2i/d_{model}})$ |
| **Learning Rate** | $lrate = d_{model}^{-0.5} \cdot \min(step^{-0.5}, step \cdot warmup^{-1.5})$ |
