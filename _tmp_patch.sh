#!/bin/bash
cd /root/autodl-tmp/mofanerf
cp -n tools/wildData_preprocess.py tools/wildData_preprocess.py.bak
sed -i 's|from get_pair_parsing import evaluate|from get_pair_parsing2 import evaluate|' tools/wildData_preprocess.py
sed -i 's|sys.path.append("SegmentCode")|sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "SegmentCode"))|' tools/wildData_preprocess.py
sed -i 's|lm_file="AlignmentCode/shape_predictor_68_face_landmarks.dat"|lm_file=os.path.join(os.path.dirname(os.path.abspath(__file__)), "AlignmentCode/shape_predictor_68_face_landmarks.dat")|' tools/wildData_preprocess.py
echo ===PATCHED_LINES===
grep -n "get_pair_parsing2\|shape_predictor\|sys.path.append\|from AlignmentCode" tools/wildData_preprocess.py
echo ===DIFF===
diff tools/wildData_preprocess.py.bak tools/wildData_preprocess.py
echo PATCH_DONE
