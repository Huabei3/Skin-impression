# 交接文档：lut3d_xyz2rgbKDitp1 导致 outnew.mat 不一致的诊断

> 目标读者：下一个会话。本文件总结已完成的诊断 + 确凿证据 + 下一步待办。
> 状态：**根因已定位到 KNN（knnsearch）环节，待 MATLAB 侧最终确认 + 决策修复方案。**

---

## 1. 任务

诊断两份渲染输出不一致（根源在 `lut3d_xyz2rgbKDitp1`）：

- Python：`D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered_python\phase2\i\f01i\H3K_01[59.0378,23.8328,43.1617]_outnew.mat`
- MATLAB：`...\I_render_stimuli\rendered\phase2\i\f01i\H3K_01[59.0378,23.8328,43.1617]_outnew.mat`

Python 渲染命令（无去重 / 有去重两种，对齐 MATLAB）：

```powershell
cd "D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python"
python main_i.py --subs f01 --first-only --point 1 --resize-factor 6 --uni
```

---

## 2. 两个猜想的验证结论

| 猜想 | 结论 | 关键证据 |
|---|---|---|
| ① Python 去重逻辑（uniquetol）与 MATLAB 不同 | ❌ **已排除** | dedup 分组 **0 差异**（`_uniquetol_matlab` 已实测对齐 MATLAB 语义） |
| ② knnsearch 逻辑 Python 与 MATLAB 不同 | ✅ **基本坐实** | 3 个差异像素的 MATLAB 值 ≈ "Python top8 前 7 邻居 + 第 9 近邻（跳过第 8 近）" 加权，err < 0.01 gray |

**一句话根因**：MATLAB `KDTreeSearcher.knnsearch(...,'K',8)`（KD-tree）与 Python `torch.cdist + topk(8)`（exhaustive 精确 top8）在「第 8 / 第 9 近邻距离极接近（gap ~1e-3）」的边界像素上，返回的**第 8 个邻居不同** → 加权 RGB 产生 1~2 gray 跳变。

---

## 3. 已排除的环节（证据链）

1. **cbrt vs pow（XYZ→Lab 内部）**：对分组无影响（0 差异）。
2. **`max(abs)` vs `max` bug**：`lut_gpu.py` L92 用 `np.max(np.abs(Lab))`，MATLAB 用 `max(max(Lab))`。但 background 的 `max(Lab)==max(abs(Lab))`（最大正值主导），**不触发**。
3. **去重分组（uniquetol）**：`_uniquetol_matlab`（`lut_gpu.py` L71-121）已实测对齐 MATLAB：排序贪心 + anchor=组内最小值比较 + 组代表=原始顺序第一个。分组 0 差异。
4. **KNN tie**：3 个像素第 8/第 9 近邻距离 gap = 1e-3~4e-3（**非 0，无 tie**）；numpy argsort 与 torch topk 的 top8 索引完全一致。
5. **foreground 区域**：完全对齐（差异 5e-12 gray，纯浮点传播，可忽略）。

> 差异全部集中在 **background 区域（logicalIndex）**。

---

## 4. 关键数据（确凿）

### 4.0 差异规模（`outnew_img`，365×274，阈值 >1e-9，`_cmp_chain.py` 实测）

- **差异像素总数 = 207 个**
- 其中 3 个「大差异」（1~2 gray）：(40,171)、(44,215)、(93,259)
- 其余 204 个「小差异」：maxdiff 从 8.2e-5（≈0.021 gray）递减到 1e-9 浮点级，全部 <0.03 gray（视觉不可见）

### 4.1 3 个大差异像素（值 0~255，`outnew*255`）

| 像素 (row,col) | MATLAB | Python | 差异 gray |
|---|---|---|---|
| (40,171) | [110.820, 86.205, 60.507] | [109.499, 84.227, 58.530] | [-1.32, -1.98, -1.98] |
| (44,215) | [106.718, 83.206, 56.921] | [105.356, 81.846, 56.236] | [-1.36, -1.36, -0.69] |
| (93,259) | [111.478, 85.473, 58.414] | [110.799, 86.152, 58.412] | [-0.68, +0.68, -0.002] |

### 4.2 KNN 邻居（用 Python 加载的 `P_labs` 计算）

| 像素 | top8 idx | d8 | d9 | gap(d9-d8) |
|---|---|---|---|---|
| (40,171) | [6700,5769,6670,5739,7631,6730,6669,4838] | 6.6644 | 6.6654 | 0.000999 |
| (44,215) | [5769,6700,5739,6670,4838,6669,7631,4808] | 6.8832 | 6.8854 | 0.002203 |
| (93,259) | [6700,5769,6670,5739,7631,6730,5800,5770] | 6.5159 | 6.5204 | 0.004476 |

**核心实证**：把每个像素的 top8 中「第 8 近邻」替换为「第 9 近邻」，其余 7 个邻居 + 权重不变，得到的 RGB 几乎精确等于 MATLAB 值：

- (40,171)：替换后 [110.815, 86.201, 60.503] vs MATLAB [110.820, 86.205, 60.507]（err=0.0048）
- (44,215)：替换后 [106.710, 83.199, 56.913] vs MATLAB [106.718, 83.206, 56.921]（err=0.0082）
- (93,259)：替换后 [111.478, 85.473, 58.413] vs MATLAB [111.478, 85.473, 58.414]（err=0.0012）

→ 说明 **MATLAB knnsearch 的 K=8 结果里，第 8 个位置装的是「第 9 近邻」，而不是「第 8 近邻」**。

---

## 5. 关键文件

| 文件 | 作用 |
|---|---|
| `I_render_stimuli/utils/lut3d_xyz2rgbKDitp1.m` | MATLAB 实现，KNN 用 `KDTreeSearcher` + `knnsearch(...,'K',8)` |
| `I_render_stimuli_python/lut_gpu.py` | Python 实现，KNN 用 `torch.cdist` + `topk(8)`（L124-138 `_knn_weighted_block`），去重 `_uniquetol_matlab` L71-121 |
| `deepskin/_verify_knn_tie.py` | 本轮诊断脚本（3 像素 top8 邻居 + 替换枚举，输出见 §4.2） |
| `deepskin/_cmp_chain.py` | 逐环节对比脚本（foreground/background 差异统计） |
| `deepskin/_verify_nan.py` | NaN/Inf 检查 + MATLAB 缓存 vs outnew 对比 |

### ⚠️ 注意：存在两个 datafile

- `datai_ipv30_phase2_3.mat`（34.2 KB，`datai_` 前缀，正向 XYZ→Lab LUT）
- `data_ipv30_phase2_3.mat`（633.53 KB，`data_` 前缀，含 `P_labs(27000,3)` + `rgb(27000,3)` + `XYZw`）

**渲染两侧（MATLAB `main_i_test.m` L17 / Python `render_core.py` L84）都用 `data_ipv30_phase2_3.mat`（大文件）**，应一致。但 `compare_phase12.m` L31 用了 `datai_ipv30_phase2_3.mat`（小文件），勿混淆。

---

## 6. 下一步（给下一个会话）

### 6.1 待确认（需要 MATLAB 环境）

对 3 个差异像素，在 MATLAB 里直接跑：

```matlab
LUT = load('data_ipv30_phase2_3.mat');
kdtree = KDTreeSearcher(LUT.P_labs);
% 对每个像素的 Lab_row（见 _verify_knn_tie.py 里硬编码的 3 个 lab 值）
indices = knnsearch(kdtree, Lab_row, 'K', 8);   % 导出这 8 个 idx
dists   = vecnorm(LUT.P_labs(indices,:) - Lab_row, 2, 2);  % 导出距离
```

对比 `indices` 是否真的「跳过了 Python exhaustive 的第 8 近邻、选入第 9 近邻」。

**要回答的核心问题**：
1. 是 MATLAB KD-tree 的数值精度/剪枝导致跳过第 8 近邻？（gap 仅 1e-3，KD-tree 用 squared-distance 剪枝，可能受浮点影响）
2. 还是 MATLAB 加载的 `P_labs` 与 Python 加载的有细微差异？（两侧路径不同，需逐位对比 `P_labs`）

### 6.2 修复方案（待决策）

- **方案 A（对齐 MATLAB）**：Python 侧改用 KD-tree KNN（如 `scipy.spatial.cKDTree` 或自定义 KD-tree），看是否能复现「跳过第 8 近」行为，做到 1:1 对齐。成本：需验证 cKDTree 与 MATLAB KDTreeSearcher 的 tie/边界行为一致。
- **方案 B（接受差异）**：3 个像素 1~2 gray 差异，视觉不可见，对后续量化评估（Pearson 等）影响可忽略。直接记录为「已知 KNN 边界差异」，不修。

### 6.3 其他待办

- ✅ 已确认：差异像素总数 = **207 个**（3 大 + 204 小），见 §4.0。
- `noFaceRGB` 缓存文件与 `outnew` 实际用的结果不一致（缓存是脏数据 247 gray 差异，outnew 用的是正确结果），若后续要复用缓存需警惕。

---

## 7. 诊断脚本位置与清理

诊断脚本散落在 `deepskin/` 根目录（`_verify_*.py`、`_diag_*.py`）与 `I_render_stimuli_python/` 下。完成任务后可清理，但建议保留 `_verify_knn_tie.py`（含 3 像素硬编码 lab + MATLAB 参考值，便于复现）。
