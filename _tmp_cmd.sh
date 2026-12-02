cd /root/autodl-tmp/mofanerf/data/fit/fitting/segRelRes_1
/root/autodl-tmp/envs/mofanerf/bin/python -c "
from PIL import Image
import numpy as np, glob
files = sorted(glob.glob('*.png')) + sorted(glob.glob('render/*.png'))
for f in files:
    a = np.array(Image.open(f).convert('RGB'))
    print('%-28s %s mean=%.1f std=%.1f' % (f, a.shape, a.mean(), a.std()))
"
echo ===DISK===
df -h /root/autodl-tmp / | tail -2
du -sh /root/autodl-tmp/mofanerf
