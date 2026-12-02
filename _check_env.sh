#!/bin/bash
cd /root/autodl-tmp/iqa_pytorch_train

echo "=== YAML configs ==="
for model in DBCNN MANIQA TReS NIMA TOPIQ_NR_Face; do
    count=$(ls options/train/deepskin/${model}/train_*.yml 2>/dev/null | wc -l)
    echo "  ${model}: ${count} yml"
done

echo ""
echo "=== Checkpoints ==="
for model in DBCNN MANIQA TReS NIMA TOPIQ_NR_Face; do
    echo "  ${model}:"
    find experiments -path "*${model}*deepskin/models/net_best.pth" 2>/dev/null | sort | while read f; do
        echo "    $f"
    done
done

echo ""
echo "=== meta_info CSV ==="
for race in SA CA AS AF; do
    if [ -f "datasets/deepskin/${race}/meta_info.csv" ]; then
        lines=$(wc -l < "datasets/deepskin/${race}/meta_info.csv")
        echo "  ${race}: meta_info.csv (${lines} lines)"
    else
        echo "  ${race}: MISSING meta_info.csv"
    fi
done
