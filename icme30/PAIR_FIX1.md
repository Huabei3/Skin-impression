## 17. 2026-12-30 审计后 D 配对修复版

本节替代第16.4节的启动顺序。停用 3ac0b94 代码包。先由负责人手动跑 AS 32/33 四轮并测速，未验收前暂缓正式训练。无需等待中心重训、LUT 或迁移。此次只部署独立代码和11张候选表，沿用现有两路图片。不要上传评分、历史记录或覆盖旧项目。保留原主模型。

### 17.1 独立部署及只读检查

把本地 ICME/report/deploy_pair_fix1 下两包及 SHA256SUMS 放到云端 /root/autodl-tmp/stage_pair_fix1。检查该实例 GPU、磁盘和其他运行。以下均为负责人手动 Bash 命令。

```bash
set -eu
D=/root/autodl-tmp
cd "$D/stage_pair_fix1"
sha256sum -c SHA256SUMS
test ! -e "$D/deepskin_pair_fix1"
test ! -e "$D/gt30_pair_fix1"
tar -xzf code_pair_fix1.tar.gz -C "$D"
tar -xzf gt_pair_fix1.tar.gz -C "$D"
```

已部署时从此处开始。plan 会写新目录，check 仅复核配置、代码、环境和图片文件清单。它不执行训练，也不保证 GPU 或全部图片可解码。

```bash
set -eu
D=/root/autodl-tmp
cd "$D/deepskin_pair_fix1"
py=/root/miniconda3/envs/deepskin/bin/python
out="$D/pair30_smoke_as_fix1"
pairargs=(--gt "$D/gt30_pair_fix1" --data "$D" --out "$out")
"$py" -B -m unittest icme30.test_guard icme30.test_step icme30.test_resume icme30.test_paired
test ! -e "$out"
"$py" -B -m icme30.paired plan "${pairargs[@]}" --seeds 666 2024 7777 --epochs 4
"$py" -B -m icme30.paired check "${pairargs[@]}"
sed -n '34,35p' "$out/pair_plan.csv"
cat "$out/provenance.json"
```

确认两行是 AS / m05 / f04 / 2024 / gated、se_gated，4轮，各1152步，配置 PAIR_NUMERIC_GUARD 为 true，mixed_precision 为 false。不要复用本地 CPU 计划。

### 17.2 仅手动启动 AS 一对

```bash
for i in 32 33; do
  "$py" -B -m icme30.paired run "${pairargs[@]}" --index "$i"
done
"$py" -B -m icme30.paired verify-smoke "${pairargs[@]}"
```

检查 numerics.jsonl 里第3轮第163批 head=6 的9个有效目标为常量，仅略去相关项。两边各1152次更新、0跳步，首批与触发批键一致，最佳权重匹配验证曲线。记录耗时和显存；若出现梯度异常，先保留日志并排查。试跑目录不执行 select/test。中断时只对未完成的对应索引执行下例，禁止多终端共用一个索引。

```bash
"$py" -B -m icme30.paired run "${pairargs[@]}" --index 32 --resume
```

恢复点在第1轮、每10轮和最后一轮。若中断时尚未产生恢复点，--resume 会隔离未完成目录并重新开始。运行环境、代码、图片或 GT 发生变化时须重新预检。完整恢复点内嵌最佳权重，会比旧版多占空间。

### 17.3 通过试跑且负责人冻结预算后才可执行

历史默认1000轮合计22464000次更新。根据试跑成本事先确定全计划轮数并设置环境变量 PAIR_EPOCHS。正式计划独立生成，禁止把4轮试跑计入。未确定预算时下面命令会退出。

```bash
: "${PAIR_EPOCHS:?请先冻结正式轮数}"
formal="$D/pair30_formal_fix1"
test ! -e "$formal"
formalargs=(--gt "$D/gt30_pair_fix1" --data "$D" --out "$formal")
"$py" -B -m icme30.paired plan "${formalargs[@]}" --seeds 666 2024 7777 --epochs "$PAIR_EPOCHS"
"$py" -B -m icme30.paired check "${formalargs[@]}"
for i in $(seq 0 95); do
  "$py" -B -m icme30.paired run "${formalargs[@]}" --index "$i"
done
"$py" -B -m icme30.paired select "${formalargs[@]}"
```

若正式批中断，用原 formalargs 对未完成项 --resume，然后从下一项继续，勿重新执行 plan 或从0重复运行。检查 selection/selection.json、validation_pairs.csv 和 architecture_comparison.xlsx 后，另行手动执行一次外层探索性评估。验证集锁定仍以四组等权宏差严格大于零才选 SE 为准。

```bash
"$py" -B -m icme30.paired test "${formalargs[@]}"
```

若评估中断，同一 test 命令加 --resume 将隔离 evaluation.partial 后按锁重跑全部入选项。已完成 evaluation 不能覆盖。
