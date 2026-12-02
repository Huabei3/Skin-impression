#!/bin/bash
cd /root/autodl-tmp/iqa_pytorch_train
. /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin

echo "============================================"
echo "  Running test_on_deepskin.py"
echo "  Models: DBCNN MANIQA TReS NIMA TOPIQ_NR_Face"
echo "  Races:  SA CA AS AF (auto)"
echo "  Time:   $(date)"
echo "============================================"

python test_on_deepskin.py --models DBCNN MANIQA TReS NIMA TOPIQ_NR_Face 2>&1

echo ""
echo "=== DONE at $(date) ==="
