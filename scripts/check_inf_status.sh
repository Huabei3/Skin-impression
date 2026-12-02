#!/bin/bash
# Usage: bash check_inf_status.sh <exp_name>
EXP=$1
BASE=/root/autodl-tmp/deepskin/predict_p/output/$EXP
for R in CA AS SA AF; do
    f=$BASE/predict_p_${R}/results/test_results.xlsx
    if [ -f "$f" ]; then
        size=$(stat -c%s "$f" 2>/dev/null || stat -f%z "$f" 2>/dev/null)
        echo "$R: DONE (${size:-?} bytes)"
    else
        echo "$R: MISSING"
    fi
done
