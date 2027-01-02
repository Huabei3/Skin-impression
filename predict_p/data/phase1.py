"""Phase 1 display calibration and scene-specific partial CAT16, before augmentation."""
import csv
import hashlib
import os
import tempfile
from pathlib import Path
import re

import numpy as np
from PIL import Image
from scipy.io import loadmat
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree


LUTS = {
    'datai_ipv18_3.mat': 'cef0543dfbdf507fbd31ca23f2864b914a48e65ddde89436b17f71d025e1171c',
    'data_ipv18_3.mat': 'a5a17601d608aafb51361f452fdc9e8151ac711861fd7b76c73245e31eb354e0',
}
LAB_SCENES = tuple(x+y for x in 'hml' for y in ('3k','4k','5k','6k','d65','7k','8k'))
TARGET = np.array([94.811, 100., 107.304])
M = np.array([[.401288,.650173,-.051461],[-.250268,1.204414,.045854],
              [-.002079,.048952,.953127]])


def expected_groups():
    scenes = ['i'+s for s in LAB_SCENES]+[f'rrs{i:02}' for i in range(1,15)]
    return {f'{s}{i:02}{scene}' for s in 'fm' for i in range(1,11) for scene in scenes}


GROUPS = expected_groups()

# gen_lastPart_new.m, for picname_check archives that predate anonymized IDs.
ALIASES = {prefix+old: f'{prefix[0]}{j:02}' for prefix, ids in (
    ('female', '01 04 06 78 41 vivo 23 51 25 69'),
    ('male', '92 97 48 59 39 vivo 21 46 22 28'),
) for j,old in enumerate(ids.split(),1)}


def canonical_group(raw):
    key = str(raw).lower()
    for old,new in ALIASES.items():
        if key.startswith(old):
            key = new + key[len(old):]
            break
    if key not in GROUPS:
        raise ValueError(f'Unknown archived scene {raw!r}')
    return key


def scene_key(name):
    match = re.fullmatch(r'([fm]\d{2}[ir][a-z0-9]+)_(\d{2})(?:_face)?', str(name).lower())
    if not match or match[1] not in GROUPS or not 1 <= int(match[2]) <= 33:
        raise ValueError(f'Unknown phase1 stimulus {name!r}')
    return match[1]


def cat16_to_d65(xyz, white, degree):
    """MATLAB CAT16_D. RGB in that function means cone responses."""
    w = np.asarray(white, dtype=np.float64)
    if w.shape != (3,) or not np.isfinite(w).all() or (M@w <= 0).any() or not 0 <= degree <= 1:
        raise ValueError('Invalid measured white or D')
    alpha = degree * w[1] / TARGET[1]
    gain = alpha * (M @ TARGET) / (M @ w) + 1. - degree
    return ((xyz @ M.T) * gain) @ np.linalg.inv(M).T


def _lab_to_xyz(lab, white):
    l, a, b = lab.T
    y = np.where(l > 7.9996, ((l+16)/116)**3, l/903.3)
    fy = np.where(y > .008856, np.cbrt(y), 7.787*y + 16/116)
    def inverse(t):
        return np.where(t**3 > .008856, t**3, (t-16/116)/7.787)
    return np.column_stack((inverse(a/500+fy), y, inverse(fy-b/200))) * white


def _xyz_to_lab(xyz, white):
    v = xyz / white
    x,y,z = np.where(v > (6/29)**3, np.cbrt(v), (841/108)*v + 4/29).T
    return np.column_stack((116*y-16, 500*(x-y), 200*(y-z)))


def cache_version():
    """Include both the transform and resize implementation plus numerical libraries."""
    import PIL
    import scipy
    import torchvision
    src = Path(__file__)
    h = hashlib.sha256()
    for file in (src, src.with_name("dataset.py")):
        h.update(file.read_bytes().replace(b"\r\n", b"\n"))
    for version in (PIL.__version__, scipy.__version__, np.__version__, torchvision.__version__,
                    *LUTS.values()):
        h.update(str(version).encode())
    return h.hexdigest()


class Phase1:
    def __init__(self, root, mode='cat16'):
        if mode not in ('cat16','lut_only'):
            raise ValueError(mode)
        self.mode = mode
        self.cache_version = cache_version()
        root = Path(root)
        for name, sha in LUTS.items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest() != sha:
                raise ValueError(f'Wrong phase1 LUT: {name}')
        f = loadmat(root/'datai_ipv18_3.mat', simplify_cells=True)
        rev = loadmat(root/'data_ipv18_3.mat', simplify_cells=True)
        self.white = f['XYZw']
        self.n = int(f['cubeL'])
        self.grid = f['lablut'].reshape((self.n,)*3+(3,), order='F')
        self.tree = cKDTree(rev['P_labs'])
        self.codes = rev['rgb']
        if f['method'] != 'linear' or not np.array_equal(self.white, rev['XYZw']):
            raise ValueError('LUT mismatch')
        table = root/'scenes.csv'
        self.sha = hashlib.sha256(table.read_bytes()).hexdigest()
        if self.sha != 'c10141cbbf888a129d99b61387d2d36fbf6f73f38af09caa6845036bf4e576a6':
            raise ValueError('Unexpected efit_p scene table. Rebuild with build_b1.py.')
        self.scenes = {}
        with table.open(encoding='utf8', newline='') as fp:
            for row in csv.DictReader(fp):
                group = row['group']
                w = np.array([float(row[k]) for k in ('X','Y','Z')])
                degree = float(row['D'])
                if group in self.scenes or not np.isfinite(w).all() or not 0 < degree <= 1:
                    raise ValueError(group)
                self.scenes[group] = w, degree
        if self.scenes.keys() != GROUPS:
            raise ValueError('Incomplete or invalid scene list')

    def rgb_to_xyz(self, rgb):
        # interp3(meshgrid(...)): first array axis G, second R, third B.
        rgb = np.asarray(rgb, dtype=np.float64)
        if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 255:
            raise ValueError('Expected RGB display codes in [0,255]')
        pos = rgb.T[[1,0,2]] * ((self.n-1)/255.)
        lab = np.column_stack([map_coordinates(self.grid[...,i], pos, order=1, mode='nearest')
                               for i in range(3)])
        return _lab_to_xyz(lab, self.white)

    def xyz_to_rgb(self, xyz, *, defer_fill=False):
        lab = _xyz_to_lab(xyz, self.white)
        dist, idx = self.tree.query(lab, k=8)
        # Keep repeated rows. Match the inverse-distance singularity and nearest
        # valid row fill used by the MATLAB noUni implementation.
        exact = dist == 0
        weights = np.divide(1., dist, where=~exact, out=np.zeros_like(dist))
        weights /= weights.sum(axis=1, keepdims=True).clip(min=1e-300)
        result = np.einsum('nk,nkc->nc', weights, self.codes[idx]).clip(0,255)
        invalid = exact.any(axis=1)
        if defer_fill:
            return result, invalid
        return self._fill(result, invalid)

    @staticmethod
    def _fill(result, invalid):
        if invalid.any():
            valid = np.flatnonzero(~invalid)
            if not valid.size:
                return np.zeros_like(result)
            bad = np.flatnonzero(invalid)
            i = valid.searchsorted(bad)
            lo, hi = valid[(i-1).clip(min=0)], valid[i.clip(max=len(valid)-1)]
            result[bad] = result[np.where(abs(bad-lo)<abs(hi-bad),lo,hi)]
        return result

    def convert(self, rgb, name, *, defer_fill=False):
        w, d = self.scenes[scene_key(name)]
        xyz = self.rgb_to_xyz(rgb)
        if self.mode == 'cat16':
            xyz = cat16_to_d65(xyz, w, d)
        return self.xyz_to_rgb(xyz, defer_fill=defer_fill)

    def image(self, image, name):
        a = np.asarray(image)
        if a.dtype != np.uint8 or a.ndim != 3 or a.shape[2] != 3:
            raise ValueError('B1 expects a decoded 8-bit RGB image')
        # MATLAB reshape traverses rows before columns. Fill missing RGB rows
        # across chunk boundaries, keeping the same ordering as the reference.
        flat = a.reshape(-1,3,order='F')
        out = np.empty_like(flat)
        invalid = np.empty(len(flat), dtype=bool)
        for i in range(0,len(flat),65536):
            batch = flat[i:i+65536]
            colors, bad = self.convert(batch, name, defer_fill=True)
            out[i:i+len(batch)] = np.floor(colors+.5)
            invalid[i:i+len(batch)] = bad
        out = self._fill(out, invalid)
        return Image.fromarray(out.reshape(a.shape, order='F'))

    def cached(self, path, name, resize, cache):
        """Cache only the deterministic, resized image, never random transforms."""
        import io
        raw = Path(path).read_bytes()
        key = hashlib.sha256(raw).hexdigest()
        folder = cache/self.cache_version/self.mode/self.sha/scene_key(name)
        file = folder/f'{key}.png'
        if file.exists():
            with Image.open(file) as image:
                image.load()
                if image.mode != "RGB" or image.size != tuple(reversed(resize.size)):
                    raise ValueError(f"Invalid Phase1 cache for {name}: {file}")
                return image.copy()
        with Image.open(io.BytesIO(raw)) as image:
            result = resize(self.image(image.convert('RGB'), name))
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            tmp = Path(f.name)
        try:
            result.save(tmp, format='PNG')
            os.replace(tmp, file)
        finally:
            tmp.unlink(missing_ok=True)
        return result
