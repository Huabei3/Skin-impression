#!/bin/bash
cd /root/autodl-tmp/mofanerf
export PYTHONPATH=/root/autodl-tmp/mofanerf/tools
export TMPDIR=/root/autodl-tmp/tmp
P=/root/autodl-tmp/envs/mofanerf/bin/python
echo "===FIT START $(date)==="
$P -u run_fit.py --filePath ./data/fit/segRelRes/1.png
echo "===FIT RC=$? ==="
find data/fit/fitting -maxdepth 3 | head -40
echo "FIT_DONE $(date)"
