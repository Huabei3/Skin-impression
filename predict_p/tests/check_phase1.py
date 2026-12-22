"""Compare each stage against the user's actual MATLAB functions."""
from pathlib import Path
import sys

import numpy as np
from scipy.io import loadmat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from predict_p.data.phase1 import Phase1, canonical_group, cat16_to_d65, scene_key, TARGET


def check():
    ref = loadmat(ROOT/'_local/matlab_reference.mat', simplify_cells=True)
    root = ROOT/'_local/phase1'
    lut = Phase1(root)
    xyz = lut.rgb_to_xyz(ref['rgb'])
    result = []
    for i, raw in enumerate(ref['names']):
        key = canonical_group(raw)
        w,d = lut.scenes[key]
        np.testing.assert_array_equal(w,ref['w'][i])
        np.testing.assert_equal(d,ref['degree'][i])
        result.append(cat16_to_d65(xyz,w,d))
        np.testing.assert_allclose(cat16_to_d65(w,w,1),TARGET*w[1]/100,atol=1e-10)
        np.testing.assert_allclose(cat16_to_d65(xyz,w,0),xyz,atol=1e-10)
    adapted = np.concatenate(result)
    out = lut.xyz_to_rgb(adapted)
    for got, k in ((xyz,'xyz'), (adapted,'adapted'), (out,'out')):
        diff = np.abs(got-ref[k])
        print(k, got.shape,'max',diff.max(),'mean',diff.mean(),'rows >1e-8',np.sum(diff.max(axis=1)>1e-8))
        np.testing.assert_allclose(got,ref[k],rtol=0,atol=1e-8)
    print('uint8 mismatch',np.count_nonzero(np.floor(out+.5)!=np.floor(ref['out']+.5)))
    for name in ['f00ih3k_01','f01ih3k_00','m11rrs01_01','f01rrs15_03','m08rrs03_34']:
        try:
            scene_key(name)
        except ValueError:
            continue
        raise AssertionError(name)
    for name in ['f01ih3k','f01ihd65','m08rrs03','m05rrs03']:
        print(name,*lut.scenes[name])
    print('RESULT: PASS')


if __name__ == '__main__':
    check()
