#!/bin/bash
P=/root/autodl-tmp/envs/mofanerf/bin
IDX="-i https://pypi.tuna.tsinghua.edu.cn/simple"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export TMPDIR=/root/autodl-tmp/tmp
export PIP_CACHE_DIR=/root/autodl-tmp/pipcache

echo "===STEP4_NUMPY_PIN==="
$P/pip install $IDX --no-cache-dir "numpy==1.23.5"
echo "RC_NUMPY=$?"
$P/python -c "import numpy; print('numpy', numpy.__version__)"

echo "===STEP5_EXTRACT_MODELS==="
cd /root/autodl-tmp/mofanerf
mkdir -p logs
tar -zxf pretrained_models.tar.gz -C ./logs/
echo "RC_TAR=$?"
find logs -maxdepth 2 | head -30
du -sh logs

echo "===STEP6_PATCH==="
cp -n tools/wildData_preprocess.py tools/wildData_preprocess.py.bak
sed -i 's|from get_pair_parsing import evaluate|from get_pair_parsing2 import evaluate|' tools/wildData_preprocess.py
sed -i 's|sys.path.append("SegmentCode")|sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "SegmentCode"))|' tools/wildData_preprocess.py
sed -i 's|lm_file="AlignmentCode/shape_predictor_68_face_landmarks.dat"|lm_file=os.path.join(os.path.dirname(os.path.abspath(__file__)), "AlignmentCode/shape_predictor_68_face_landmarks.dat")|' tools/wildData_preprocess.py
echo "--- diff ---"
diff tools/wildData_preprocess.py.bak tools/wildData_preprocess.py

echo "===STEP7_VERIFY_IMPORTS==="
cd /root/autodl-tmp/mofanerf
$P/python -c "import numpy, torch, cv2, scipy, dlib, imageio, matplotlib, sklearn, skimage, pyshtools, face_alignment; print('ALL_IMPORTS_OK'); print('numpy', numpy.__version__); print('torch', torch.__version__, torch.cuda.is_available()); print('dlib', dlib.__version__)"
echo "RC_IMPORTS=$?"

echo "===DISK==="
df -h /root/autodl-tmp | tail -1
du -sh /root/autodl-tmp/envs/mofanerf
echo "ALL_DONE $(date)"
