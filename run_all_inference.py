#!/usr/bin/env python3
"""在所有4台实例上检查checkpoint并启动推理（不停止训练）"""
import subprocess
import time

PORTS = {
    1: ("root@connect.westb.seetacloud.com", 17461),
    2: ("root@connect.westd.seetacloud.com", 36828),
    3: ("root@connect.westb.seetacloud.com", 33724),
    4: ("root@connect.westb.seetacloud.com", 48039),
}

EXPERIMENTS = [
    ("baseline",       "v3",              "simple_cnn",  "simple_cnn",  None),
    ("ablation_face_only", "v3",          "simple_cnn",  "simple_cnn",  "ablation_face_only"),
    ("ablation_concat",    "v3",          "simple_cnn",  "simple_cnn",  "ablation_fusion_type=concat"),
    ("ablation_resnet50",  "v3",          "resnet50",    "resnet50",    None),
]

RACES = ["SA", "CA", "AS", "AF"]

INFERENCE_SCRIPT = """
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
ATTR_DIR=/root/autodl-tmp/gt

EXP_NAME="{exp_name}"
RGB={rgb}
GBL={gbl}
EXTRA="{extra}"

for RACE in SA CA AS AF; do
    CKPT=$OUT/$EXP_NAME/predict_p_$RACE/checkpoints/best_model.pth
    if [ ! -f "$CKPT" ]; then
        echo "[$EXP_NAME $RACE] SKIP: checkpoint not found at $CKPT"
        continue
    fi
    echo "[$EXP_NAME $RACE] Starting inference (ckpt: $CKPT)"
    CMD="python predict_p/test_only.py \
        --model-variant v3 --rgb-backbone $RGB --global-backbone $GBL \
        --race $RACE --data-root $DATA --gt-excel $GT --output-root $OUT \
        --exp-name $EXP_NAME \
        --multi-head --attributes all --attribute-gt-dir $ATTR_DIR \
        --resume $CKPT"
    if [ -n "$EXTRA" ]; then
        for e in $EXTRA; do
            CMD="$CMD --$e"
        done
    fi
    echo "Running: $CMD"
    nohup bash -c "$CMD" > /tmp/inference_$EXP_NAME"_"$RACE.log 2>&1 &
    echo "  PID=$! (background, log=/tmp/inference_$EXP_NAME"_"$RACE.log)"
    sleep 2
done
"""

def ssh_cmd(port, cmd):
    return ["ssh", "-o", "StrictHostKeyChecking=no",
            "-o", "ConnectTimeout=15", "-p", str(port),
            f"root@localhost" if port == 22 else f"root@connect.westb.seetacloud.com",
            cmd.replace("@HOST@", f"root@connect.westb.seetacloud.com")]

def run(instance, port, host, exp_name, rgb, gbl, extra):
    print(f"\n{'='*60}")
    print(f"Instance {instance} ({host}:{port}) — {exp_name}")

    # 先检查 checkpoint 是否存在
    check_cmd = "; ".join(
        f'test -f /root/autodl-tmp/deepskin/predict_p/output/{exp_name}/predict_p_{r}/checkpoints/best_model.pth && echo "{r}=FOUND" || echo "{r}=MISSING"'
        for r in RACES
    )

    host_for_cmd = host
    ssh_base = ["ssh", "-o", "StrictHostKeyChecking=no",
                "-o", "ConnectTimeout=15", "-p", str(port)]

    r = subprocess.run(ssh_base + [f"root@{host_for_cmd}", check_cmd],
                      capture_output=True, text=True)
    print(f"  Check result: {r.stdout.strip()}")

    if "MISSING" in r.stdout and "FOUND" not in r.stdout:
        print(f"  SKIP: no checkpoints found")
        return

    script = INFERENCE_SCRIPT.format(
        exp_name=exp_name, rgb=rgb, gbl=gbl, extra=extra or ""
    )

    # 直接提交后台执行（不等待输出）
    r2 = subprocess.run(ssh_base + [f"root@{host_for_cmd}", f"bash -l -c '{script}'"],
                       capture_output=True, text=True, timeout=30)
    print(f"  SSH submit output: {r2.stdout.strip()[:300]}")
    if r2.stderr:
        print(f"  SSH stderr: {r2.stderr.strip()[:200]}")


for instance, (host, port) in PORTS.items():
    for exp_name, variant, rgb, gbl, extra in EXPERIMENTS:
        run(instance, port, host, exp_name, rgb, gbl, extra)
        time.sleep(1)

print("\n\nAll inference jobs submitted!")
