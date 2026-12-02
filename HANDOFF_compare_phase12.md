# HANDOFF — compare_phase12.py（phase1 vs phase2 LUT 渲染对比）

> 交接时间：2026-08-17
> 给下一个会话的 agent 快速接手用。任务已基本完成，核心产物均已生成。

---

## 1. 任务目标

对比同一渲染流程在两套 LUT 下的输出差异：

- **phase1**：`datai_ipv35_3.mat`（`XYZw=[335.0658, 349.6662, 411.2852]`，`cubeL=35`）
- **phase2**：`datai_ipv30_phase2_3.mat`（`XYZw=[342.1240, 360.1208, 399.8185]`，`cubeL=30`）

对比口径：逐像素 RGB → `lut3d_rgb2xyz1`（两套 LUT 各自正算）→ XYZ → Lab（各自白点）→ mask 内 CIEDE2000 逐点统计 + `get_average` 平均 Lab 色差，输出 xlsx 报告。

## 2. 产物位置（全部已生成）

| 文件 | 路径 | 说明 |
|---|---|---|
| 对比脚本 | `D:/work/VIVOSkinExpe/PeggySkinBackup/A_code/C_VIVO_skin_project/I_render_stimuli_python/compare_phase12.py` | 16 KB，可直接运行 |
| 最终报告 | 同目录 `compare_phase12.xlsx` | 43 KB，145 行 × 24 列 |
| 快速测试 | 同目录 `compare_phase12_fast_test.xlsx` | 验证用（f01i/HD65 单点） |

**注意**：脚本与报告都在 `PeggySkinBackup` 备份目录下（不在 `deepskin` 工作区内）。

## 3. 运行结果摘要

- **145 个渲染点全部成功**（i 组 52 个 / rs 组 93 个，31 个 subject），总耗时 ~1965s
- 核心指标 `dE_avg_p1p2`（两点平均 Lab 色差）：**mean=0.690, min=0.302, max=1.485**
- 逐点 dE2000 max 范围约 3–4.7，量级合理（两代 LUT 差异很小）
- xlsx 含 2 个 sheet：`summary`（每点一行）+ `meta`（LUT 参数/白点等）

## 4. 关键实现要点（如需继续迭代必读）

- **MATLAB 1:1 复刻**：`lut3d_rgb2xyz1`（interp3 linear → `lab2xyz2(P,'user',XYZw)`）；`get_average`（i/rs 组 `if_wei` 规则：`NO_WEI_I={f04i,f05i,f06i,m04i,m06i}`，rs 同理用 r 后缀）；`wd65_scaled = wd65/100*XYZw_LUT[1]`
- **性能优化（重要）**：
  1. 仅对 mask 内像素（`bull_weight>0`）计算，与全图数学等价（weight=0 像素贡献为 0）
  2. `_trilinear` 用手写向量化 trilinear + 扁平索引 gather（`vals.reshape(-1,3)[flat_idx]`），比 `RegularGridInterpolator` 快 ~30 倍
  3. 单点从 ~106s → ~3s
- **已修复的 bug**：Windows 下 `glob("*.jpg")` 大小写不敏感导致 `.JPG` 重复匹配 → 已改为按 `suffix.lower()` 手动过滤
- 脚本内含 `--check-rgi` 开关可抽样对比 trilinear 与 scipy 插值的一致性（已验证数学等价）

## 5. 用法

```
python compare_phase12.py                       # 全部渲染点（i+rs）
python compare_phase12.py --group i             # 仅 i 组
python compare_phase12.py --subs f01i f04i      # 仅指定 subject
python compare_phase12.py --names HD65 rs05     # 仅指定 stimulus 前缀
python compare_phase12.py --limit 2             # 快速验证
python compare_phase12.py --out <path>.xlsx
```

依赖模块（脚本目录下，均已存在）：`data_io.py`（load_mat/imread）、`mask.py`（read_bull）、`color_utils.py`（xyz2lab/lab2xyz2/deltaE2000，全向量化）。环境：Windows + Python313。

## 6. 数据路径

- 渲染输出（输入）：`PeggySkinBackup/A_code/C_VIVO_skin_project/I_render_stimuli/rendered_python/`
  - i 组：`phase2/i/{subject}/`（f04i 33 点 + 其余 9 subject 共 19 点）
  - rs 组：`rs/{subject}/`
- phase1 LUT：`PeggySkinBackup/A_code/C_VIVO_skin_project/A_characterization/display_model/datai_ipv35_3.mat`
- phase2 LUT：`D:/work/VIVOSkin_phase2/display/model_interp/datai_ipv30_phase2_3.mat`
- mask：`I_render_stimuli/mask/`（按 subject/stimulus 匹配）

## 7. 遗留问题 / 待办（下一步可选）

1. **`dE_target_p1/p2`（~24）偏大，语义未完全确认**：文件名中 `[L,a,b]` = `dlab_CATed`（CAT 调整后目标），不是直接渲染目标，与最终输出的 dE 关系需在 MATLAB `main_i_test.m` 里进一步核对。如需对外报告建议只引用 `dE_avg_p1p2` 和逐点统计列。
2. **MATLAB `rendered/` 目录只有 phase2 少量测试输出，无 phase1 完整渲染** → 无法做"MATLAB phase1 输出 vs Python phase2 输出"的像素级对照，只能做"同一 jpg 用两套 LUT 反算"的对比（当前做法）。
3. **可选交叉验证**：MATLAB 侧已有 `I_render_stimuli_python/xyz_phase2_comparison.xlsx` 参考输出，若后续有人工核对需求可用它对 python 侧 XYZ 数值做抽样校验。
4. 如需重新跑完整对比，预计耗时 ~33 分钟（可在后台执行）；只跑 i 组约 12 分钟。

## 8. 相关源码位置（PeggySkinBackup 备份）

- MATLAB 原版：`I_render_stimuli/utils/lut3d_rgb2xyz1.m`、`I_render_stimuli/main_i_test.m`（含 `plot_pic_dE`）、`I_render_stimuli/utils/img_AddRender_simp.m`
- Python 渲染主流程：`I_render_stimuli_python/main_i.py`、`main_rs.py`、`lut_gpu.py`、`plot_colorcard_xyz2rgb.py`（含已验证的 lut3d 复刻）
- 模块：`data_io.py` / `mask.py` / `color_utils.py` / `render_core.py`
