#!/bin/bash
# 临时脚本：在 inst1 配置 vivorender 环境（不动 deepskin 环境）
set -e
PY=/root/autodl-tmp/envs/vivorender/bin/python
PIP=/root/autodl-tmp/envs/vivorender/bin/pip

echo "--- deepskin env torch (只读参考) ---"
/root/miniconda3/envs/deepskin/bin/python -c "import torch; print(torch.__version__, 'cuda:', torch.cuda.is_available())" 2>/dev/null || echo "deepskin env 无 torch 或无法导入"

echo "--- 安装基础依赖 ---"
$PIP install -i https://pypi.tuna.tsinghua.edu.cn/simple numpy pandas scipy pillow

echo "--- 安装 CPU torch ---"
$PIP install --index-url https://download.pytorch.org/whl/cpu torch

echo "=== 验证 ==="
$PY -c "import numpy,pandas,scipy,PIL; print('numpy', numpy.__version__, '| pandas', pandas.__version__, '| scipy', scipy.__version__, '| pillow', PIL.__version__)"
$PY -c "import torch; print('torch', torch.__version__, 'cuda:', torch.cuda.is_available())"
echo "=== ALL DONE ==="
