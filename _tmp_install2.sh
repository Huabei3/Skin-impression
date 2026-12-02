#!/bin/bash
P=/root/autodl-tmp/envs/mofanerf/bin
IDX="-i https://pypi.tuna.tsinghua.edu.cn/simple"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export TMPDIR=/root/autodl-tmp/tmp
export PIP_CACHE_DIR=/root/autodl-tmp/pipcache

echo "===STEP3A_DLIB_BIN==="
$P/pip install $IDX --no-cache-dir --timeout 60 dlib-bin
echo "RC_DLIBBIN=$?"

echo "===STEP3B_OTHERS==="
$P/pip install $IDX --no-cache-dir --timeout 60 pyshtools==4.10.4 face-alignment==1.3.5 scikit-image==0.19.3
echo "RC_OTHERS=$?"

echo "===VERIFY==="
$P/python -c "import dlib; print('dlib', dlib.__version__); print('dlib ok')"
echo "V_DLIB=$?"
$P/python -c "import pyshtools; from pyshtools.rotate import djpi2, SHRotateRealCoef; print('pyshtools', pyshtools.__version__)"
echo "V_PYSH=$?"
$P/python -c "import face_alignment; print('face_alignment ok')"
echo "V_FA=$?"
$P/python -c "import skimage; print('skimage', skimage.__version__)"
echo "V_SK=$?"

echo "===DISK==="
du -sh /root/autodl-tmp/envs/mofanerf
df -h /root/autodl-tmp | tail -1
echo "ALL_DONE $(date)"
