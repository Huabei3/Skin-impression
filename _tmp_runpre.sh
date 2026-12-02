#!/bin/bash
cd /root/autodl-tmp/mofanerf
export PYTHONPATH=/root/autodl-tmp/mofanerf/tools
export TMPDIR=/root/autodl-tmp/tmp
P=/root/autodl-tmp/envs/mofanerf/bin/python
echo "===PREPROCESS START $(date)==="
$P ./tools/wildData_preprocess.py --filePath ./data/fit/
echo "===PREPROCESS RC=$? ==="
echo "===OUTPUT TREE==="
find data/fit -maxdepth 2 | head -40
echo "PRE_DONE $(date)"
