"""Debug f01i cross-ref details."""
from pathlib import Path
from PIL import Image
import re, os
from collections import defaultdict

base = Path("/root/autodl-tmp/toMax_full")
sf = "f01i"
d2max = base / "rendered_2max" / sf
dface = base / "rendered_face" / sf
dmask = base / "mask" / sf
duv = base / "rendered_face_uv" / sf

def parse_scene(fname):
    m = re.match(r"(.+?)_\d{2}$", str(fname).rsplit(".", 1)[0])
    return m.group(1) if m else None

jpg_files = sorted(d2max.glob("*.jpg"))
scene_groups = defaultdict(list)
for f in jpg_files:
    scene = parse_scene(f.stem)
    if scene:
        scene_groups[scene].append(f)

print(f"Total scenes: {len(scene_groups)}")
print(f"Files: {len(jpg_files)}")

# Check first 3 scenes in detail
for scene, files in list(sorted(scene_groups.items()))[:3]:
    print(f"\n--- Scene: {scene} ({len(files)} files) ---")
    
    # 1. Count check
    print(f"  Count: {len(files)}/33 = {'OK' if len(files)==33 else 'MISSING'}")
    
    # 2. Dimension check
    dims = set()
    sizes = set()
    for f in files:
        try:
            img = Image.open(f)
            dims.add(img.size)
            sizes.add(os.path.getsize(f))
            img.close()
        except Exception as e:
            print(f"  OPEN ERR: {f.name}: {e}")
    print(f"  Dims: {dims} (equal={len(dims)==1})")
    print(f"  Sizes: {len(sizes)} unique (equal={len(sizes)==1})")
    
    # 3. Cross-ref first and last file
    for idx in [1, 33]:
        stem = f"{sf}{scene}_{idx:02d}"
        face_p = dface / f"{stem}_face.jpg"
        uv_p = duv / f"{stem}_face_uv.npy"
        
        scene_short = scene[len(sf):]
        scene_lower = scene_short.lower()
        mask_found = any(f.stem.lower() == scene_lower for f in dmask.iterdir() if f.is_file())
        
        if idx == 1:
            print(f"  [_{idx:02d}] face={face_p.exists()}, uv={uv_p.exists()}, mask={mask_found}")

print("\n=== DONE ===")
