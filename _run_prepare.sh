#!/bin/bash
cd /root/autodl-tmp/iqa_pytorch_train
. /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin

echo "=== Generating meta_info.csv for all 4 races ==="
python prepare_deepskin_data.py --all-races

echo ""
echo "=== Verify ==="
for race in SA CA AS AF; do
    if [ -f "datasets/deepskin/${race}/meta_info.csv" ]; then
        lines=$(wc -l < "datasets/deepskin/${race}/meta_info.csv")
        echo "  ${race}: meta_info.csv (${lines} lines) OK"
    else
        echo "  ${race}: STILL MISSING!"
    fi
done
