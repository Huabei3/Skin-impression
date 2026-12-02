#!/bin/bash
set -e
cd /root/autodl-tmp/iqa_pytorch_train

echo "=== Step 1: Rename experiments train_X_Y → X_Y_deepskin ==="
for dir in experiments/train_*; do
    oldname=$(basename "$dir")
    # train_DBCNN_AF → DBCNN_AF_deepskin
    model_race="${oldname#train_}"
    newname="${model_race}_deepskin"
    if [ -d "$dir" ] && [ ! -d "experiments/$newname" ]; then
        mv "$dir" "experiments/$newname"
        echo "  $oldname → $newname"
    fi
done

echo ""
echo "=== Verify ==="
ls -d experiments/*_deepskin/ | wc -l
echo "dirs with _deepskin suffix"

echo ""
echo "=== Step 2: Git add + commit + push ==="
git add -A
git commit -m "restore net_best.pth checkpoints for 6 models × 4 races; fix experiment dir naming to {model}_{race}_deepskin"
git push origin iqa_pytorch_train
echo "=== PUSH DONE ==="
