#!/bin/bash
cd /root/autodl-tmp/iqa_pytorch_train

# Create missing version.py
cat > pyiqa/version.py << 'EOF'
__version__ = "0.1.0"
EOF

echo "Created pyiqa/version.py:"
cat pyiqa/version.py

# Also ensure setup.py / setup.cfg doesn't cause issues
# Test import
. /root/miniconda3/etc/profile.d/conda.sh && conda activate deepskin
python -c "import pyiqa; print('pyiqa import OK, version:', pyiqa.__version__)" 2>&1

echo ""
echo "=== Rerunning test ==="
nohup bash /root/autodl-tmp/_run_test.sh > /root/autodl-tmp/test_output.log 2>&1 &
sleep 3
tail -20 /root/autodl-tmp/test_output.log
