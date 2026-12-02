# Skin Color Preference 跨域适配：可行性 + 论文 + 保姆级教程 + 发表路线

> 日期：2026-07-20  
> 前置阅读：`simple_ml/fm_on_skin_preference_guide.md`

---

## 1. 你的域差距定义

```
域差距三层结构:
┌────────────────────────────────────────────┐
│ Gap 1: 种族域 (Race Domain)                │
│ CA(白) ↔ AS(东亚) ↔ SA(南亚) ↔ AF(非洲)   │
│ 肤色分布、面部结构、光影反射、文化审美全不同 │
├────────────────────────────────────────────┤
│ Gap 2: 光照域 (Lighting Domain)            │
│ Lab(i, 21种受控光源) ↔ Real(r, 14种自然光) │
├────────────────────────────────────────────┤
│ Gap 3: 组合域 (Combined)                   │
│ CA-Lab → AF-Real: 肤色+光照双重shift       │
└────────────────────────────────────────────┘

当前做法: 4种族各训一个模型，每模型只见过300-500张图
理想目标: 跨种族共享特征，或从一个种族快速适配到另一个
```

## 2. 六条技术路线总览（从易到难）

| Level | 路线 | 训练成本 | 论文核心 | 代码改动量 |
|:--|:--|:--|:--|:--|
| 0 | Cross-Race Zero-Shot | 零训练 | 直接测，建基线 | ~100行新脚本 |
| 1 | Multi-Race Joint Training | 正常训练 | DSBN(LIQA) / AdaBN / FiLM | ~80行改现有文件 |
| 2 | Domain Adversarial (DANN) | 正常训练 | GRL+域分类器 | ~60行 |
| 3 | Source-Free UDA (LIQA) | 轻量适应 | LIQA / SHOT / TENT | ~120行 |
| 4 | Test-Time Adaptation | 极轻量 | TENT / BN_Adapt | ~20行 |
| 5 | Domain Generalization | 正常训练 | MixStyle / SWAD / CORAL | ~80行 |

**推荐优先级**：Level 0(必做) → Level 1(最高ROI) → Level 3(LIQA风格,发论文最加分)

---

## 3. Route 0：Cross-Race Zero-Shot（基线，必须跑）

**目的**：确定域差距到底多大——CA训练的模型直接测AS/SA/AF的Pearson r是多少。

详细代码见 `cross_domain_adaptation_appendix.md` 的 §A。

```bash
# 1) 训练4个种族的模型（已有命令）
for RACE in CA AS SA AF; do
    python predict_p/train.py --model-variant v3 --rgb-backbone resnet50 \
        --race $RACE --data-root /root/autodl-tmp --batch-size 128 \
        --output-root /root/autodl-tmp/deepskin/predict_p/output \
        --exp-name cross_race_baseline
done

# 2) 交叉测试（新建 cross_race_test.py）
for SRC in CA AS SA AF; do
    for TGT in CA AS SA AF; do
        [ "$SRC" != "$TGT" ] && python predict_p/cross_race_test.py \
            --src-race $SRC --tgt-race $TGT \
            --data-root /root/autodl-tmp \
            --output-root /root/autodl-tmp/deepskin/predict_p/output
    done
done
# 输出12个 JSON: {src}_to_{tgt}.json → 建一个4×4 Pearson r 矩阵
```

**预期结果表格**（示例，需实际跑）：

```
Cross-Race Pearson r (01Preference)
┌───────┬──────┬──────┬──────┬──────┐
│ Src→Tgt│  CA  │  AS  │  SA  │  AF  │
├───────┼──────┼──────┼──────┼──────┤
│ CA    │  X   │ ~.35 │ ~.25 │ ~.15 │  ← 白种人模型在非洲人上表现最差
│ AS    │ ~.40 │  X   │ ~.30 │ ~.20 │
│ SA    │ ~.30 │ ~.35 │  X   │ ~.25 │
│ AF    │ ~.20 │ ~.25 │ ~.30 │  X   │
└───────┴──────┴──────┴──────┴──────┘
```

**这个故事价值**：如果 AF 模型在 CA 上只有 0.20 Pearson r，说明模型学了**种族特定的肤色调映射**而非通用的皮肤美感概念——这就是跨域适配的动机。

---

## 4. Route 1：Multi-Race Joint Training（最高ROI）

### 4.1 思路

```
            ┌─────────────────────────────┐
[CA batch]─►│  Shared Backbone (ResNet50)  │
[AS batch]─►│                              │──► 10-Head Predictor
[SA batch]─►│  + DSBN: 4种族各自独立BN     │
[AF batch]─►│    (LIQA风格的Dom-Spec BN)   │
            └─────────────────────────────┘

数据量: 300-500×4≈2000张 ← 小样本过拟合大幅缓解
DNBS作用: 各肤色分布的归一化统计量独立，但卷积权重共享
```

### 4.2 参考论文

| # | 论文 | 发表 | 关键模块 | 你的文件夹 |
|:--|:--|:--|:--|:--|
| 1 | **LIQA**: Lifelong BIQA | TIP 2022 | DSBN + SFUDA | ✅ 已有 |
| 2 | **AdaBN**: Revisiting BN for DA | 2017 | 每域独立BN | ⚠️ 需下载 |
| 3 | **DomainBed**: In Search of Lost DG | NeurIPS 2021 | DG最佳实践 | ⚠️ 需下载 |
| 4 | **FiLM**: Visual Reasoning with Conditioning | AAAI 2018 | 特征级域条件 | ⚠️ 需下载 |

### 4.3 代码改造（最小侵入）

**Step 1**: `predict_p/models/face_stream.py` 加 DSBN

```python
class DomainSpecificBN2d(nn.Module):
    """LIQA风格: 每domain独立BN, 仅替换backbone最后一层BN"""
    def __init__(self, num_domains, num_features):
        super().__init__()
        self.bns = nn.ModuleList([nn.BatchNorm2d(num_features) for _ in range(num_domains)])

    def forward(self, x, domain_id):
        out = torch.zeros_like(x)
        for d in range(len(self.bns)):
            mask = (domain_id == d)
            if mask.any():
                out[mask] = self.bns[d](x[mask])
        return out
```

**Step 2**: `predict_p/train.py` 加 `--multi-race` 参数

```python
parser.add_argument("--multi-race", action="store_true",
    help="联合训练 CA+AS+SA+AF，每个 batch 带 domain_id")
```

**Step 3**: 在 trainer 中做多域训练循环

```python
def multi_race_train_epoch(self):
    """轮询4个race的dataloader, 每个batch带domain_id"""
    loaders = [self.loader_CA, self.loader_AS, self.loader_SA, self.loader_AF]
    domain_ids = [0, 1, 2, 3]
    for batches in zip(*loaders):
        for batch, did in zip(batches, domain_ids):
            outputs = self.model(batch['face_rgb'].cuda(), domain_id=did)
            # ... loss, backward
```

完整代码见 `cross_domain_adaptation_appendix.md` §B。

---

## 5. Route 3：Source-Free UDA（LIQA 风格，发论文最加分）

### 5.1 为什么这条路线最值得做

**LIQA 是 IQA 领域首个引入 SFUDA 的工作**，发表于 TIP 2022。你的场景是它最自然的迁移：

| LIQA 原场景 | 你的场景 |
|:--|:--|
| 源域: KADID-10K (合成失真) | 源域: CA 种族 (标注评分) |
| 目标域: KonIQ-10K (自然失真) | 目标域: AF 种族 (无标注/少量标注) |
| DSBN 按失真类型分 | DSBN 按种族分 |
| 评价: SROCC, PLCC | 评价: Pearson r, MAE |

**创新点：LIQA 没做过跨种族肤色偏好的 SFUDA → 你是第一个。**

### 5.2 三步走框架

```
Phase 1: Source Training (源种族有监督)
  Train on CA (全部 labeled data)
  → 保存 best_model.pth

Phase 2: Target Adaptation (目标种族无监督, ~10 epochs)
  用 CA 模型在 AF 无标签数据上做 SFUDA
  只优化 DSBN 的 γ, β（~5000 参数, 极轻量）
  
  L_total = L_ent - λ_div·L_div + λ_gau·L_gau
  ┌──────────────┬────────────────────────────────┐
  │ L_ent (熵最小) │ 预测要自信，不要在0.5附近徘徊    │
  │ L_div (多样性) │ 不同样本的预测互不相同，避免坍缩  │
  │ L_gau (高斯)  │ 预测分布趋向高斯(μ≈0.5, σ≈0.15)  │
  └──────────────┴────────────────────────────────┘

Phase 3: Evaluation (目标种族有监督评测)
  在 AF 的 test set 上算 Pearson r → 对比 Phase 0 (NoAdapt) vs Phase 2 (SFUDA)
```

### 5.3 参考论文

| # | 论文 | 发表 | 你文件夹 | 核心价值 |
|:--|:--|:--|:--|:--|
| 1 | **LIQA** | TIP 2022 | ✅ | SFUDA for IQA 框架 |
| 2 | **SHOT**: Source Hypothesis Transfer | ICML 2020 | ⚠️ | SFUDA 基石(伪标签+信息最大化) |
| 3 | **TENT**: Test-Time Adaptation by Entropy | ICLR 2021 | ⚠️ | 最轻量的BN-only适配 |
| 4 | **DG-MMGD**: Synthetic-to-Authentic UDA for BIQA | CVPR 2024 | ⚠️ | CGI→Real的域适应,与你的CGI场景直接相关 |

### 5.4 代码骨架

```python
class SkinSFUDA:
    """LIQA风格的无源域适应, 应用到DeepSkin"""
    
    def __init__(self, source_model, num_domains=4):
        self.model = source_model
        # 冻结 backbone, 只让 DSBN 的 affine 参数可训练
        for n, p in self.model.named_parameters():
            if 'dsbn' not in n:
                p.requires_grad_(False)
    
    def compute_loss(self, preds, batch_size):
        """三个自监督损失, LIQA Eq.(8-10)"""
        probs = preds.sigmoid().clamp(1e-8, 1-1e-8)  # [0,1]
        
        # 熵最小化: -∑ p·log(p) + (1-p)·log(1-p)
        L_ent = -(probs * probs.log() + (1-probs) * (1-probs).log()).mean()
        
        # 多样性: -batch_mean·log(batch_mean), 最大化→取负
        batch_mean = probs.mean()
        L_div = -batch_mean * (batch_mean + 1e-8).log()
        
        # 高斯正则: 约束 μ≈0.5, σ≈0.15
        mu, sigma = probs.mean(), probs.std()
        L_gau = (mu - 0.5)**2 + (sigma - 0.15)**2
        
        return L_ent - 0.3 * L_div + 0.1 * L_gau
    
    def adapt(self, target_loader, epochs=10, lr=1e-4):
        """无监督域适应主循环"""
        opt = torch.optim.Adam(
            [p for n,p in self.model.named_parameters() if 'dsbn' in n], lr=lr)
        for ep in range(epochs):
            for batch in target_loader:
                preds = self.model(batch['face_rgb'].cuda())  # 无GT!
                loss = self.compute_loss(preds, preds.size(0))
                opt.zero_grad(); loss.backward(); opt.step()
```

完整代码见 `cross_domain_adaptation_appendix.md` §C。

---

## 6. 论文下载清单

### 需下载的论文（按优先级）

| 优先级 | 论文 | arxiv | 用途 |
|:--|:--|:--|:--|
| ★★★★★ | **SHOT** | 2002.08546 | SFUDA基石, Route 3需引用 |
| ★★★★★ | **DG-MMGD** | CVPR 2024 | Synthetic→Real DA for BIQA, 与CGI场景直接相关 |
| ★★★★ | **MixStyle** | 2104.02008 | Route 5最简便的DG方法 |
| ★★★★ | **SWAD** | 2102.08604 | Route 5 flat-minima DG |
| ★★★ | **AdaBN** | 1603.04779 | DSBN的前身 |
| ★★★ | **DomainBed** | 2007.01434 | DG实验框架 |
| ★★★ | **DANN** | 1505.07818 | Route 2对抗域适应 |
| ★★★ | **CDAN** | 1705.10667 | Route 2条件域对抗 |
| ★★ | **TENT** | 2006.10726 | Route 4测试时适应 |
| ★★ | **CORAL** | 1607.01719 | 协方差对齐 |

**最低阅读要求（3篇）**：LIQA(已有) + SHOT + MixStyle

---

## 7. 发表路线

### 7.1 故事主线

> "Source-Free Domain Adaptation for CGI Skin Preference Assessment Across Ethnicities"

**核心贡献 3 条**：
1. **首次将 SFUDA 引入皮肤偏好预测领域** — LIQA 在跨失真类型上做 SFUDA，你扩展到跨种族肤色
2. **CGI Skin Domain Gap 的系统量化** — 4×4 cross-race Pearson r 矩阵，量化种族域差距
3. **极轻量适配** — 仅调 DSBN 的 ~5000 参数，10 epochs 无监督适应即可缩小 Gap

### 7.2 实验矩阵（27 个实验，2-3 周可跑完）

```
每个实验在 4 个种族上独立评估→ 每个实验产出 4 个 Pearson r

A) Baseline (6实验):
   A1: ResNet50 per-race (现有)
   A2: CLIP frozen per-race
   A3: DINOv2 frozen per-race
   B1-B3: Multi-race Joint (Route 1) × {ResNet50, CLIP, DINOv2}

C) Cross-Race Zero-Shot (12实验):
   C: 4×3=12组 cross-race 测试 (Route 0)

D) SFUDA (12实验):
   D: 4源×3目标=12组 CA→AS, CA→SA, ... (Route 3)

E) Domain Generalization (3实验):
   E1-E3: MixStyle × {ResNet50, CLIP, DINOv2} (Route 5)
```

### 7.3 投稿目标

```
阶段 1: Workshop (1-2月)
  CVPR/ICCV Workshop 或 ACM MM Workshop
  4页短论文，展示 A+C+D 的结果

阶段 2: 中档会议 (在Workshop基础上+2月)
  ACM MM / BMVC / WACV
  8页，加 Joint Training + MixStyle 分析
  
阶段 3 (可选): 期刊扩展 (+3月)
  扩展 30%+ 新内容 → IEEE T-MM 或 SPIC
```

**最推荐的投稿点**：ACM Multimedia (MM) — 皮肤+种族+CGI+感知是天然MM话题。

### 7.4 最小可行论文（4 周可完成）

**只需跑 15 个实验**：
```
A1-A3: baseline per-race (已有)
C: 12组 cross-race zero-shot (新建cross_race_test.py)
D_CA→AF: 1组 SFUDA (Route 3, 最极端的跨种族适应)
```

**故事线**：
- ResNet50 baseline 在这 4 种族上表现如何 → Cross-race zero-shot 揭示了多严重的域差距 → LIQA 风格的 SFUDA 能否缩小这个差距 → 结论

这 15 个实验 + 你的 CGI 数据集的独特性 = **足以投 ACM MM Workshop 或 BMVC**。

---

## 8. 四周执行计划

```
Week 1: Route 0 (Cross-Race Zero-Shot)
  □ 写 cross_race_test.py
  □ 跑 4×4=16 组跨种族测试
  □ 建 Pearson r 矩阵热力图

Week 2: Route 1 (Multi-Race Joint Training)
  □ 修改 face_stream.py 加 DSBN
  □ 修改 train.py 加 --multi-race
  □ 跑 Joint Training × 3 backbone

Week 3: Route 3 (SFUDA, 核心)
  □ 实现 LIQA 风格 SFUDA 适配器
  □ 选最极端的2组: CA→AF, AF→CA
  □ 对比 NoAdapt vs SFUDA 的 Pearson r 提升

Week 4: 写作
  □ 整理实验表格 + 可视化
  □ 写 Workshop 论文 4 页草稿
  □ 精读 SHOT + MixStyle 论文
```

---

## 9. 不需要下载的论文（你文件夹里已有且相关）

| 文件 | 论文 | 对跨域适配的直接价值 |
|:--|:--|:--|
| `LIQA Lifelong Blind Image Quality Assessment.pdf` | LIQA (TIP 2022) | ★★★★★ SFUDA核心方法 |
| `论文精读总结_LIQA_LIQE_DINOv2.md` | 三篇精读笔记 | ★★★★★ LIQA的DSBN+SFUDA已解析 |
| `16_AdaptFormer...pdf` | AdaptFormer (NeurIPS 2022) | ★★★ ViT的域适应模块 |
| `19_Boosting IQA...Transformer Adaptation...pdf` | Transformer IQA适配 | ★★★ IQA+域适应 |
| `26_AM-RADIO...Reduce All Domains Into One.pdf` | 多域统一FM | ★★★ 多域融合思路 |
| `17_QLoRA...pdf` `18_DoRA...pdf` | 参数高效微调 | ★★ LoRA/DoRA也可用作域适配 |
