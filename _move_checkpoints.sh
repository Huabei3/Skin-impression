#!/bin/bash
cd /root/autodl-tmp
for model_dir in DBCNN HyperIQA MANIQA NIMA TOPIQ_NR_Face TReS; do
    for race in AS CA SA AF; do
        src="$model_dir/$race/net_best.pth"
        dst="iqa_pytorch_train/experiments/train_${model_dir}_${race}/models/net_best.pth"
        if [ -f "$src" ]; then
            mkdir -p "$(dirname "$dst")"
            cp "$src" "$dst"
            echo "OK: train_${model_dir}_${race}"
        fi
    done
done

# Cleanup
rm -rf DBCNN HyperIQA MANIQA NIMA TOPIQ_NR_Face TReS _net_best_upload.tar.gz

echo ""
echo "=== VERIFY ==="
find iqa_pytorch_train/experiments -name "net_best.pth" | sort
echo ""
echo "=== DONE ==="
