# CFD 3.0.1 → STIM-CNN 推理改动清单

> 目标：用已训练好的 **A13 / A14 / A15**（`ablation_delta_lab_v3` / `ablation_delta_l_only_v3` / `ablation_lab_vec_v3`）
> 对 **CFD 3.0.1**（1207 张，8 个 nation 组）做**纯推理**，输出每个属性的偏好分与 Lab。
>
> 云端唯一真源：`/root/autodl-tmp/deepskin`（当前活跃实例 westb:25576）。
> 本清单只描述**要让 CFD 跑通需要动什么**，以及**哪些改动会改变结论口径**（必须你知情）。

---

## 0. 方案选择：新写一个入口，而不是改 `test_only.py`

| 方案 | 评价 |
|---|---|
| 改 `test_only.py` 支持无 GT | ❌ 它有 778 行、与 `toMax` GT 强耦合（`load_per_attribute_gt`、`compute_metrics_for_column`、`write_deltae_sheets` 全部假设"有 GT"）。改成"无 GT"会牵动 5 个函数，容易把现有 3 个实验的测试链路弄坏 |
| **新增 `predict_p/infer_cfd.py`（推荐）** | ✅ 只复用 `Config` / `PredictPNetwork` / checkpoint 加载这三块，数据集与导出全部新写。`test_only.py` 一行不动，A13/A14/A15 在 toMax 上的结果不受影响 |

**结论：新增 `predict_p/infer_cfd.py`，`test_only.py` 不改。**

---

## 1. 已完成的部分（本地，datetime 2026-11-08）

| 项 | 状态 | 位置 |
|---|---|---|
| mask 并入图像目录 | ✅ 1207 个，命名 `{stem}-mask.png` | `CFD Version 3.0.1\Images\CFD\{subj}\` |
| face 分支输入 | ✅ **1207 张正方形 PNG**（含 610 张非 N 表情），尺寸 w=h | 同上 `{stem}-face.png` |
| 人脸检测 | ✅ YuNet（OpenCV 5 已无 `CascadeClassifier`），1207/1207 检出，0 兜底 | `prepare/prepare_cfd_face.py` |
| 路径体检表 | ✅ 8 个 sheet × 1207 行，三列绝对路径 | `cfd\processed\cfd_input_paths.xlsx` |
| 云端 `Dataset._resolve_image_path` | ✅ 已改为 `.png` 优先、`.jpg` 兜底 | `predict_p/data/dataset.py`（已上传 25576，toMax 回归通过） |
| CFD 数据上传云端 | ❌ **尚未上传**（本地 1.40 GB 原图 + 1.60 GB face） | 见《指令合集.md》CFD 段第 0 步 |

---

## 2. 改动清单总表

### A. 机械层（纯语法 / 管道，不改变结论）

| # | 位置 | 改什么 | 风险 |
|---|---|---|---|
| A1 | `predict_p/data/dataset.py` `_resolve_image_path` | `.png → .jpg → .jpeg` 解析 | ✅ 已做，且对 toMax 逐位兼容（只有 jpg 时行为不变） |
| A2 | `predict_p/infer_cfd.py`（新建） | argparse：`--cfd-root --face-subdir --gt-free --resume --exp-name --lab-point-mode --race-ckpt --batch-size --num-workers --output` | 低：写错立刻报错 |
| A3 | 同上 | `Config.get_config_dict()` + `MODEL_VARIANT=v3 / MULTI_HEAD=True / ATTRIBUTE_HEAD_NAMES=10 个 / ABLATION_LAB_CENTER / ABLATION_LAB_VEC / LAB_DELTA_CHANNELS` 与 ckpt 对齐 | 低，但**必须与 ckpt 一致**（见 C2） |
| A4 | 同上 | `torch.load(..., map_location="cpu")` → `strict=False` 加载 + **key 差集打印** | 低；差集非空即说明 flag 不匹配 |
| A5 | 同上 | 导出 xlsx（sheet= nation，行=一张图，列=路径 + 分数 + Lab） | 低 |

### B. 数据对齐 / loading 策略（**会改变口径，需知情**）

| # | 改动 | 为什么要改 | 口径影响 |
|---|---|---|---|
| **B1** | 枚举方式：扫描 `{cfd_root}/{subj}/CFD-*.{jpg,png}`，**排除 `*-face.*` 与 `*-mask.*`**；`original_name` = 文件名 stem（含表情后缀，如 `CFD-WF-001-009-HO`），`sheet` 概念替换为 `subj`（如 `WF-001`） | 原 `_load_data` 是**从 GT excel 的 sheet/行反推文件名**，CFD 没有 GT | 无 GT ⇒ 只输出预测值，不计算任何指标 |
| **B2** | **关闭 race 过滤**：不再调用 `_apply_race_overrides`（那会把样本按 `07/08` 之类 ID 过滤成 4620 张） | CFD 的 `subj` 是 `WF-001` 这种，和 `f04i/m09r` 体系无关 | 不加这一步会得到空数据集 |
| **B3** | 单一 loader：`shuffle=False`、`batch_size=16`、`num_workers=4`；**不做 train/val/test 划分** | 推理不需要划分 | — |
| **B4** | 预处理必须与 **val/test 分支**完全一致：`Resize((224,224)) → ToTensor → ImageNet normalize`；**无随机增强** | 训练时 train 分支有翻转/旋转/ColorJitter，用错会得到分布外输入 | 用错会静默拉低所有分数 |
| **B5** | face 分支读 `{subj}/{stem}-face.png`；**global 分支读 `{subj}/{stem}.png/.jpg`（原图）**（你已确认） | 训练时 global 就是"脸+背景原图" | 与训练同口径 |
| **B6** | `lab_point` 的替代（仅 A13/A14 需要）：**用 face 裁剪的平均 Lab** 充当 `lab_values(i_point,:)` | CFD 没有 `Peggy_VIVO_table.mat` 的 fit_table | ⚠️ **口径不一致**，见 §4.1 |
| **B7** | 不做 `mask` 的任何处理（网络不读 mask；mask 只留给你的后处理/统计） | 训练时也没用 mask | 无 |

### C. 网络结构（**关键：不改结构，但必须对齐开关**）

| # | 事项 | 说明 |
|---|---|---|
| **C1** | **网络结构零改动** | 仍是 v3：`face_stream(simple_cnn) + global_stream(simple_cnn) → gated fusion → 10 score heads + 10 center heads`。CFD 原图/face 都是 RGB，通道数与 toMax 一致 |
| **C2** | **ckpt 与 flag 必须一一对应，否则静默失效** | 三个实验的 ckpt 只差 `lab_vec_*` 与 center 头语义：<br>• A13：`--ablation-lab-vec --ablation-delta-lab --lab-delta-channels Lab`<br>• A14：`--ablation-lab-vec --ablation-delta-lab --lab-delta-channels L`<br>• A15：`--ablation-lab-vec`（无 delta）<br>漏掉 `--ablation-lab-vec` ⇒ `lab_vec_merge` 权重在 `strict=False` 下被**随机初始化**，输出完全无效且不报错。**必须打印 key 差集并断言为空** |
| **C3** | `data_parallel` / AMP | 推理用 `torch.no_grad()` + `model.eval()`，AMP 可选（建议关，避免数值差异） |
| **C4** | 10 个 score head 的语义 | 云端 `dataset.py` 无多属性 GT，**10 个头实际都在学 01Preference**（见《改动清单.md》§7.1，A9 十头互相关 min=0.9997）。⇒ CFD 上 10 列分数是**同一个预测器的 10 个副本**，不能当成"10 个属性的独立预测"写进论文 |
| **C5** | center head 的 3 维输出 | A15 = `lab_center`（可直接用）；A13/A14 = delta（必须加回 `lab_point` 才能得到 Lab） |

### D. 输出（新写，不走 `export_to_xlsx`）

| # | 内容 |
|---|---|
| D1 | 单个 xlsx：**sheet = nation**（AF/AM/BF/BM/LF/LM/WF/WM），**行 = 一张图** |
| D2 | 列：`图片名` \| `原图路径` \| `score_01Preference` … `score_10Ruddy`（10 列）\| `L* a* b*`（3 列，已还原）\| `lab_point`（3 列，A13/A14 的加回项） |
| D3 | 不写 `Overall_*` / `DeltaE_*` / `PerGroup_*`（没有 GT，写了也是 NaN） |
| D4 | 保留 `RawData` 风格的逐行明细，方便你自己用 pandas 再做统计 |

---

## 3. 目录与命名约定（新入口读这些）

```
/root/autodl-tmp/cfd/
├── Images/CFD/{subj}/CFD-{nation}-{serial}-{idx}-{expr}.jpg      # ← global 分支（原图）
│                    CFD-{nation}-{serial}-{idx}-{expr}-face.png  # ← face 分支
│                    CFD-{nation}-{serial}-{idx}-{expr}-mask.png  # ← 不读，仅留档
└── (可选) cfd_input_paths.xlsx
```

- `{nation}` ∈ {AF, AM, BF, BM, LF, LM, WF, WM}；`{expr}` ∈ {N, HO, HC, A, F}
- 一张图 = 一个 `stem`（**不是** 一个人，BF/BM/WF/WM 每人 2–4 个表情）

---

## 4. 三个必须你知情的口径问题

### 4.1 CFD 上的 `lab_point` 是"代理值"，A13/A14 的绝对 Lab 不可当真

- 训练时 `lab_values(i_point,:)` 来自 `fit_table`，它是**该 stimulus 的渲染光源 Lab**（D65 等），不是像素均值；
- CFD 没有 `fit_table`，唯一可得代理是**face 裁剪的平均 Lab**（`cv2.cvtColor(...,COLOR_BGR2Lab)`）；
- 两者相关但不等价（光源色 × 皮肤反射率 vs 像素均值）。

**因此建议：**

| 实验 | CFD 上的用法 | 可信度 |
|---|---|---|
| **A15**（直接回归 `lab_center`） | **主结果** | ✅ 不需要 `lab_point`，无近似 |
| A13 / A14（delta） | 仅作探索：`lab = delta + face_mean_lab` | ⚠️ 有近似，写论文时要么不用、要么明确标注 |

### 4.2 10 个属性头同目标（既有问题，不是本次引入）

CFD 的 10 列分数高度共线（≈0.9997），**报告时可只保留 `score_01Preference`**，其余 9 列留作记录。

### 4.3 用哪个 race 的 ckpt

每个实验有 4 个族裔专用 ckpt（`predict_p_SA/CA/AS/AF`）。CFD 是"跨族裔"数据，三种做法：

| 做法 | 说明 | 建议 |
|---|---|---|
| 只用某一个 race ckpt | 最省事，但引入族裔偏置 | 仅做快速验证时用 |
| **4 个 ckpt 各跑一遍，取平均** | 4× 计算，约 (1207 张 × 4) ≈ 20 分钟/实验 | ✅ **推荐**，并在 xlsx 里保留 4 个 sheet 便于做区间估计 |
| 4 个 ckpt 分别输出 + 报告方差 | 更严谨，可写"跨族裔稳定性" | 论文正式结果用这个 |

---

## 5. 落地后自检清单

| # | 检查 | 通过标准 |
|---|---|---|
| 1 | 数据集条数 | **1207**（AF 57 / AM 52 / BF 295 / BM 231 / LF 56 / LM 52 / WF 236 / WM 228） |
| 2 | 路径解析 | 与 `cfd_input_paths.xlsx` 逐行一致；face 缺失 0、global 缺失 0 |
| 3 | 输入张量 | `face_rgb (B,3,224,224)`、`global_rgb (B,3,224,224)`；`face` 与 `global` 不是同一张图 |
| 4 | ckpt key 差集 | **空**（否则 flag 不匹配，结果无效） |
| 5 | 输出分布 | `score` 落在 (0,1) 且标准差 > 0.01（若全是 0.5，说明 head 未加载） |
| 6 | Lab 量级 | A15 的 `L*` 中位数 ≈ 50–65、`a*`/`b*` 在 ±30 内；若 `L*≈0` 说明没加载到 center head |

---

## 6. 预期产出

```
/root/autodl-tmp/deepskin/predict_p/output_cfd/
├── A15_cfd_inference.xlsx        ← 主结果（4 个 race ckpt 各一个 sheet 组，或均值）
├── A13_cfd_inference.xlsx        ← 探索（lab_point 近似）
└── A14_cfd_inference.xlsx        ← 探索（lab_point 近似）
```

每个 xlsx：8 个 nation sheet × 1207 行（按 nation 拆分后各自行数见 §5-1）。

---

## 7. 不做的事（避免误伤）

1. **不改** `test_only.py`、`trainer.py`、`network.py`、`train.py`；
2. **不重训**、不改任何超参、不动 ckpt；
3. **不把 CFD 混进训练集**（CFD 没有 preference 标签，混进去只会污染）；
4. 不删 `toMax` 的任何数据或结果。
