#!/bin/bash
P=/root/autodl-tmp/envs/mofanerf/bin
IDX="-i https://pypi.tuna.tsinghua.edu.cn/simple"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export TMPDIR=/root/autodl-tmp/tmp
export PIP_CACHE_DIR=/root/autodl-tmp/pipcache
export PATH=$P:$PATH
mkdir -p $TMPDIR $PIP_CACHE_DIR

echo "===START=== $(date)  TMPDIR=$TMPDIR"

echo "===STEP1_TORCH==="
$P/pip install $IDX --no-cache-dir --timeout 60 torch==2.4.1 torchvision==0.19.1
echo "STEP1_RC=$?"

echo "===STEP1_CHECK==="
$P/python -c "import torch, torchvision; print('torch', torch.__version__, 'cuda_ver', torch.version.cuda); print('avail', torch.cuda.is_available(), torch.cuda.get_device_name(0)); print('cap', torch.cuda.get_device_capability(0)); print('tensor', (torch.zeros(3).cuda()+1).cpu())"
echo "STEP1_CHECK_RC=$?"

echo "===STEP2_SCI==="
$P/pip install $IDX --no-cache-dir --timeout 60 "numpy==1.23.5" "scipy==1.10.1" "opencv-python==4.8.1.78" "Pillow==9.5.0" "imageio==2.31.6" "imageio-ffmpeg==0.4.9" "matplotlib==3.7.5" "scikit-learn==1.3.2" tqdm
echo "STEP2_RC=$?"

echo "===STEP2_CHECK==="
$P/python -c "import numpy, cv2, scipy, matplotlib, sklearn, imageio; print('numpy', numpy.__version__, 'cv2', cv2.__version__, 'scipy', scipy.__version__)"
echo "STEP2_CHECK_RC=$?"

echo "===STEP3_EXTRA==="
$P/pip install $IDX --no-cache-dir --timeout 60 dlib==19.24.2 pyshtools==4.10.4 face-alignment==1.3.5 scikit-image==0.19.3
echo "STEP3_RC=$?"

echo "===STEP3_CHECK==="
$P/python -c "import dlib, pyshtools; print('dlib', dlib.__version__, 'pyshtools', pyshtools.__version__)"
echo "STEP3_CHECK_RC=$?"

echo "===DISK==="
du -sh /root/autodl-tmp/envs/mofanerf
df -h /root/autodl-tmp / | tail -3
echo "ALL_DONE $(date)"
