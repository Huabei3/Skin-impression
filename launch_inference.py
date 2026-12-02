#!/usr/bin/env python3
"""Launch inference on all 4 instances, one SSH call per instance (background)"""
import subprocess, sys, os

HOSTS = {
    1: ("root@connect.westb.seetacloud.com", 17461),
    2: ("root@connect.westd.seetacloud.com", 36828),
    3: ("root@connect.westb.seetacloud.com", 33724),
    4: ("root@connect.westb.seetacloud.com", 48039),
}

SCRIPT_TEMPLATE = r"""
set -e
cd /root/autodl-tmp/deepskin
. /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin

DATA=/root/autodl-tmp
GT=/root/autodl-tmp/gt/toMax_gt_01Preference.xlsx
OUT=/root/autodl-tmp/deepskin/predict_p/output
ATTR_DIR=/root/autodl-tmp/gt

EXP_NAME="{exp_name}"
RGB_BACKBONE="{rgb}"
GBL_BACKBONE="{gbl}"
RACE_LIST="SA CA AS AF"

# Optional ablation flags
{extra_lines}

for RACE in $RACE_LIST; do
    CKPT="$OUT/$EXP_NAME/predict_p_$RACE/checkpoints/best_model.pth"
    if [ ! -f "$CKPT" ]; then
        echo "[$EXP_NAME][$RACE] SKIP (no checkpoint)"
        continue
    fi
    echo "[$EXP_NAME][$RACE] Starting inference..."
    CMD="python predict_p/test_only.py \
        --model-variant v3 \
        --rgb-backbone $RGB_BACKBONE \
        --global-backbone $GBL_BACKBONE \
        --race $RACE \
        --data-root $DATA \
        --gt-excel $GT \
        --output-root $OUT \
        --exp-name $EXP_NAME \
        --multi-head \
        --attributes all \
        --attribute-gt-dir $ATTR_DIR \
        --resume $CKPT \
        {extra_args}"

    nohup bash -c "$CMD" > /tmp/inf_$EXP_NAME"_"$RACE.log 2>&1 &
    echo "[$EXP_NAME][$RACE] PID=$! log=/tmp/inf_$EXP_NAME"_"$RACE.log"
    sleep 3
done
echo "DONE launching {exp_name}"
"""

EXPERIMENTS = [
    {
        "name": "baseline",
        "rgb": "simple_cnn",
        "gbl": "simple_cnn",
        "extra_lines": "",
        "extra_args": "",
    },
    {
        "name": "ablation_face_only",
        "rgb": "simple_cnn",
        "gbl": "simple_cnn",
        "extra_lines": 'EXTRA_FLAGS="--ablation-face-only"',
        "extra_args": "--ablation-face-only",
    },
    {
        "name": "ablation_concat",
        "rgb": "simple_cnn",
        "gbl": "simple_cnn",
        "extra_lines": 'EXTRA_FLAGS="--ablation-fusion-type concat"',
        "extra_args": "--ablation-fusion-type concat",
    },
    {
        "name": "ablation_resnet50",
        "rgb": "resnet50",
        "gbl": "resnet50",
        "extra_lines": "",
        "extra_args": "",
    },
]

# 每个实验对应哪个实例
EXP_INSTANCE = {
    "baseline": 1,
    "ablation_face_only": 2,
    "ablation_concat": 3,
    "ablation_resnet50": 4,
}

def run_on_instance(instance_id, host, port, experiments):
    script_lines = []
    for exp in experiments:
        script = SCRIPT_TEMPLATE.format(
            exp_name=exp["name"],
            rgb=exp["rgb"],
            gbl=exp["gbl"],
            extra_lines=exp["extra_lines"],
            extra_args=exp["extra_args"],
        )
        script_lines.append(script)

    full_script = "\n".join(script_lines)
    # Write to a temp file to avoid quoting hell
    local_script = f"/tmp/inference_inst{instance_id}.sh"
    remote_script = f"/tmp/run_inf_{instance_id}.sh"

    with open(local_script, "w") as f:
        f.write(full_script)

    # SCP the script
    scp_cmd = ["scp", "-o", "StrictHostKeyChecking=no", "-P", str(port),
               local_script, f"root@{host}:{remote_script}"]
    r = subprocess.run(scp_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  [Instance {instance_id}] SCP failed: {r.stderr[:200]}")
        return
    print(f"  [Instance {instance_id}] Script uploaded")

    # Execute it in background (bash -l for login shell, so conda init works)
    ssh_cmd = ["ssh", "-o", "StrictHostKeyChecking=no",
               "-o", "ConnectTimeout=15", "-p", str(port),
               f"root@{host}",
               f"bash -l {remote_script} &"]
    r = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=20)
    print(f"  [Instance {instance_id}] Launch output: {r.stdout[:300]}")
    if r.stderr:
        print(f"  [Instance {instance_id}] stderr: {r.stderr[:200]}")

# Launch each instance in parallel
jobs = []
for instance_id, (host, port) in HOSTS.items():
    exps = [e for e in EXPERIMENTS if EXP_INSTANCE[e["name"]] == instance_id]
    if not exps:
        print(f"Instance {instance_id}: no experiments assigned")
        continue
    print(f"\n--- Instance {instance_id} ({host}:{port}) ---")
    import threading
    t = threading.Thread(target=run_on_instance, args=(instance_id, host, port, exps))
    t.start()
    jobs.append(t)

for t in jobs:
    t.join()

print("\nAll inference jobs launched!")
