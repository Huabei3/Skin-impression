# DeepSkin 项目二

## 16. 2026-12-30 项目二四项手动入口

本节基于 deepskin-module-20261217。仅负责人在核验版本和数据后逐段手动运行。各输出目录只用于一次运行。云端代码需先同步本分支的 icme30、predict_p，保留原 predict_p/output。四组 baseline 沿用原项目目录。旧版 deepskin 和 deepskin_module 分支都不是本次交付版本。

### 16.1 环境及 GT

以下 Bash 片段共享变量。把本地 report/GT30/v1 中 11 张 xlsx 和 fit.json.gz 放在独立 gt30 目录，把 paper_writing/ICME_GT_check_20261230 中 8 个历史 profile JSON.gz 放在 history30。不要覆盖 gt。把 report/LUT30_v1 下 whitelist.csv、labels.csv 放在 lut30，mos.csv 留在本地。云端未执行这些部署。使用历史权重与可信项目文件。缺少 scikit-learn、scikit-image、openpyxl 等依赖时先在 deepskin 环境补齐。

```bash
set -eu
D=/root/autodl-tmp
cd "$D/deepskin_module"
py=/root/miniconda3/envs/deepskin/bin/python
export DEEPSKIN_CODE="$PWD" DEEPSKIN_DATA="$D" MASK_ROOT="$D/mask"
export TRACE_OUT="$D/gt30_audit" TRACE_GT="$D/gt30" TRACE_HISTORY="$D/history30"
export TRACE_POINTS="$D/peggy/lab_point_by_name.csv" TRACE_FIT="$TRACE_GT/fit.json.gz"
test ! -e "$TRACE_OUT"
"$py" -B icme30/trace.py all --jobs 4
"$py" -B icme30/impact.py > "$TRACE_OUT/affected_experiments.csv"
```

核对 train_loading_sources_fixed.xlsx 的十个属性、分数掩码和来源指纹后，单独决定是否重训中心监督。切换只通过显式路径。恢复历史读取时改用原 gt，同时使用全新实验名。不得把新结果写入老实验。

```bash
for g in AS AF SA CA; do
  "$py" -B -m predict_p.train --model-variant v3 --split-mode legacy --race "$g" \
    --multi-head-loss-mask --data-root "$D" --output-root "$PWD/predict_p/output" \
    --gt-excel "$TRACE_GT/toMax_gt.xlsx" --attribute-gt-dir "$TRACE_GT" \
    --exp-name ICME_ablation_lab_center_fixed30_v3 --num-workers 4 --batch-size 16 \
    --seed 666 --rgb-backbone simple_cnn --global-backbone simple_cnn \
    --ablation-lab-center --lab-point-csv "$TRACE_POINTS"
done
```

### 16.2 LUT699

本地 PowerShell 从仓库根重新导出时，先给 $p 赋值为 ICME 根，输出改用未使用目录。历史 boxes.csv 只提供几何与哈希。CFD 采用 face_report.csv 最终方框，LDS 复用哈希匹配的 Yunet 框。仅在云端读取 LUT JPEG，原版目录只读空间标注。待定混合标签保留空值。

```powershell
$p='D:/work/Pub Plan/ICME'
python -m icme30.metadata D:/work/AndroidStudio/Emma700Remote/stimuli.csv D:/work/Emma_thesis "$p/report/GT30/boxes.csv" "$p/report/LUT30_recheck"
```

```bash
L="$D/lut30"
"$py" -B -m icme30.lut prepare "$L/whitelist.csv" "$L/prepare"
"$py" -B -m icme30.lut check "$L/prepare/pairs.csv" "$L/check"
# 确认 rejects 为空、四组数量和权重后才启动正式推理
"$py" -B -m icme30.lut predict "$L/prepare/pairs.csv" "$L/predict"
```

取回 predict/pairs.csv 到本地 report/LUT30_v1/predicted.csv。先检查 checkpoint_sha 和 mapping.csv，再在本地运行。images.csv 保存原始 p、1+5p 和 MOS，metrics.xlsx 给出两种尺度的 STRESS、CV、r。预期 CFD 597、LDS 101、合计 698 个有效预测。

```powershell
$L='D:/work/Pub Plan/ICME/report/LUT30_v1'
python -B -m icme30.lut metrics "$L/predicted.csv" "$L/eval" --mos "$L/mos.csv"
matlab -batch "addpath icme30; verify_metrics('$L/eval')"
```

### 16.3 E00–E10

仅使用 B 的 LUT CFD 子集。默认输出 predict_p/output_transfer。E00 与新 cfd.csv 对照。每个权重每个种子独立处理。未提供 --labels 时可执行无标签方法，输出不含人评指标。预检不优化，--run 才执行。若单跑与套件同时使用，分开保管输出，避免汇总同一身份的重复预测。

```bash
entry=predict_p/scripts/run_cfd_transfer.py
"$py" -B "$entry" --suite ten --plan
common=(--pairs "$L/prepare/pairs.csv" --labels "$L/labels.csv" --reference "$L/predict/cfd.csv" --target Emma_MOS --image-version lut --folds 5)
for pair in AS:AF,AM AF:BF,BM SA:LF,LM CA:WF,WM; do
  "$py" -B "$entry" "${common[@]}" --race-ckpt "${pair%%:*}" --cfd-nations "${pair#*:}" --suite ten --dry-run
done
```

单项示例。--fold 取 0 到 4，省略则跑全部折。E00 zero、E02 adabn、E07 coral、E08 mmd、E09 rsd、E10 dann、source 只接收 0。E01 probe 可用 8、16、32、64、all。E03 lpft、E04 l2sp、E05 ranking、E06 multitask 用 16、32、64、all。可选 --feature face/global/fused/score、--linear、--scope face/global/both、--tail、--gap、--within、--rank-only、--weight、--steps、--alpha。E06 辅助任务仅预算内可见。source、mean、lab、head、aux0 为套件对照。

```bash
"$py" -B "$entry" "${common[@]}" --race-ckpt AS --cfd-nations AF,AM --method zero --seed 666 --run
"$py" -B "$entry" "${common[@]}" --race-ckpt AS --cfd-nations AF,AM --method probe --shots 32 --seed 666 --fold 0 --run
```

整套运行与上面的单项示例择一。每组每种子 230 折，先核对 E00 再解释其他方法。summary.xlsx 由落盘结果独立汇总，按种子、身份重采样 2000 次，95% 区间仅反映固定预测的身份抽样波动。

```bash
for seed in 666 2027 3407; do
  for pair in AS:AF,AM AF:BF,BM SA:LF,LM CA:WF,WM; do
    "$py" -B "$entry" "${common[@]}" --race-ckpt "${pair%%:*}" --cfd-nations "${pair#*:}" --suite ten --seed "$seed" --run
  done
done
"$py" -B -m predict_p.transfer.summary predict_p/output_transfer "$D/transfer_summary30"
```

### 16.4 配对验证

默认复用四个历史外层身份，属于探索性复核。16 个内折 × 3 个种子 × 2 架构。每折整个人留出，内层仅 rs02 共33张验证，内层其他场景排除。FP32、batch 16、drop_last、无梯度累积、每轮验证、1000轮。按成功更新计数，不足则阻止锁定。两架构共享初始参数与首批键摘要。预检后核对每行预算，确保有足够 GPU 时间和磁盘。

```bash
pairargs=(--gt "$TRACE_GT" --data "$D" --out "$D/pair30")
"$py" -B -m icme30.paired plan "${pairargs[@]}" --seeds 666 2024 7777 --epochs 1000
"$py" -B -m icme30.paired check "${pairargs[@]}"
```

从零开始的行号与 pair_plan.csv 数据行对应。单项、断点和整批命令分别使用。每10轮保存断点。已完整运行的行不得重复启动。

```bash
"$py" -B -m icme30.paired run "${pairargs[@]}" --index 0
# 仅同配置中断后使用
"$py" -B -m icme30.paired run "${pairargs[@]}" --index 0 --resume
```

```bash
for i in $(seq 0 95); do
  "$py" -B -m icme30.paired run "${pairargs[@]}" --index "$i"
done
"$py" -B -m icme30.paired select "${pairargs[@]}"
```

先检查 selection/architecture_comparison.xlsx 的 failures 和 validation_pairs.csv。每次严格提高才更新最佳 epoch，同分取早。各 race 内配对差等权，再对四组等权，宏平均 SE 减 gated 大于零才选 SE。完整计划生成 selection/selection.json 后方可执行下面一次评估。不得依据测试结果改架构、内折或种子。

```bash
"$py" -B -m icme30.paired test "${pairargs[@]}"
```

### 16.5 输出和回归

迁移运行目录 manifest.json 记录配置、模型与数据摘要，splits.csv 记录可见身份，history.csv 记录阶段和损失，predictions.csv 保存折外值，metrics.json 由汇总程序生成。域方法核对 source_verified.csv。默认冻结 BN，全批目标头 20 步每阶段，L2-SP 不按参数量归一，MMD 为有偏多核估计，RSD 不含 BMP。不得把模拟结果写入正式目录。切换不同变体或数据版本时分别保管结果目录。

```bash
python -B -m unittest icme30.test_data icme30.test_paired predict_p.transfer.test_methods predict_p.transfer.test_split predict_p.transfer.test_oof
python -B predict_p/tests/check_cfd_audit_fixes.py
python -B predict_p/tests/check_B1B2B3.py
```

D 配对已按审计修复。第16.4节启动顺序由 [第17节](PAIR_FIX1.md) 替代。先完成独立 AS 四轮手动验收。
