"""Build a private calibration pack from measured whites, never from scores."""
import argparse
import csv
import hashlib
from pathlib import Path
import shutil
import sys

import h5py
import numpy as np
from scipy.io import loadmat

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from predict_p.data.phase1 import LUTS, LAB_SCENES, scene_key, expected_groups, canonical_group


def build(analysis, real, display, checks, data, dest):
    lab = loadmat(analysis/'optimizedD/neutral_gray/combi_XYZw_i.mat', simplify_cells=True)
    result = {}
    for s in 'fm':
        for n in range(1, 11):
            person = f'{s}{n:02}'
            with h5py.File(real/f'{person}.mat', 'r') as f:
                rw = f['XYZwpre_mea'][()].T
                rc = f['model_tcp_mean'][()].T[:, 0]
            for kind in 'ir':
                prefix = person+kind
                ref = loadmat(checks/prefix/'non_model/01Preference/labNscore'/f'{prefix}picname_check.mat',
                              simplify_cells=True, variable_names=['picname_check', 'XYZw_pre', 'D'])
                gray = loadmat(analysis/'optimizedD/backGroundGray'/f'{prefix}.mat')['xyz_gray']
                for j, raw in enumerate(ref['picname_check']):
                    group = canonical_group(raw)
                    if not group.startswith(prefix) or group in result:
                        raise ValueError(group)
                    if kind == 'i':
                        i = LAB_SCENES.index(group[4:])
                        cct, white = lab['CCT_combi'][i], lab['XYZ_combi'][i]
                    else:
                        i = int(group[6:])-1
                        cct, white = rc[i], rw[i]
                    # calculateD(CCT, 0, 'efit_p', E). E is traced but unused by this branch.
                    degree = min(1., .9193 * (1. - 500.1675 / float(cct)))
                    np.testing.assert_array_equal(white, ref['XYZw_pre'][j], err_msg=group)
                    np.testing.assert_equal(degree, ref['D'][j], err_msg=group)
                    result[group] = [group, i+1, j+1, cct, gray[j, 1], *white, degree]
    if result.keys() != expected_groups():
        raise ValueError('Scene list differs from the expected 20 x 35 groups')
    expected = {f'{key}_{j:02}' for key in result for j in range(1, 34)}
    for folder, suffix in [('rendered_face','_face'), ('rendered_2max','')]:
        names = set()
        for f in (data/folder).glob('*/*'):
            if f.suffix.lower() not in {'.jpg', '.jpeg', '.png'}:
                continue
            stem = f.stem.lower()
            if not stem.endswith(suffix):
                raise ValueError(f)
            name = stem.removesuffix(suffix)
            if scene_key(name)[:4] != f.parent.name.lower() or name in names:
                raise ValueError(f)
            names.add(name)
        if names != expected:
            raise ValueError((folder, len(names), sorted(names ^ expected)[:5]))
        print(folder, len(names), 'unique names verified')
    for name, digest in LUTS.items():
        if hashlib.sha256((display/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    dest.mkdir(parents=True, exist_ok=False)
    for name in LUTS:
        shutil.copyfile(display/name, dest/name)
    with (dest/'scenes.csv').open('x', newline='', encoding='utf8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('group,source_row,group_row,CCT,E,X,Y,Z,D'.split(','))
        w.writerows(result[key] for key in sorted(result))
    print(len(result), 'groups match saved XYZw_pre and D exactly')
    print('scenes.csv',hashlib.sha256((dest/'scenes.csv').read_bytes()).hexdigest())


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ['analysis', 'real', 'display', 'checks', 'data', 'dest']:
        p.add_argument('--'+key, type=Path, required=True)
    build(**vars(p.parse_args()))
