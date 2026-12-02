"""Debug cross-reference paths."""
from pathlib import Path

base = Path("/root/autodl-tmp/toMax_full")

# Check f01i
sf = "f01i"
d2max = base / "rendered_2max" / sf
dface = base / "rendered_face" / sf
dmask = base / "mask" / sf
duv = base / "rendered_face_uv" / sf

print(f"=== {sf} ===")
print(f"2max exists: {d2max.is_dir()}, files: {len(list(d2max.glob('*.jpg')))}")
print(f"face exists: {dface.is_dir()}, files: {len(list(dface.glob('*.jpg')))}")
print(f"mask exists: {dmask.is_dir()}, files: {len(list(dmask.iterdir()))}")
print(f"uv exists: {duv.is_dir()}, files: {len(list(duv.glob('*.npy')))}")

# Sample files
j2max = sorted(d2max.glob("*.jpg"))
print(f"\n2max samples: {[f.name for f in j2max[:5]]}")

# Check if rendered_face has corresponding files
stem = j2max[0].stem  # e.g. f01ih3k_01
face_path = dface / f"{stem}_face.jpg"
print(f"\n2max: {j2max[0].name}")
print(f"face: {stem}_face.jpg → exists: {face_path.exists()}")

# Check mask
scene = stem[:-3]  # f01ih3k
print(f"\nScene: {scene}")
for ext in (".JPG", ".jpg", ".jpeg", ".png", ".PNG"):
    p = dmask / f"{scene}{ext}"
    if p.exists():
        print(f"mask: {p.name} → EXISTS")
        break
else:
    print(f"mask: {scene}.* → NOT FOUND")
    print(f"mask dir contents: {[f.name for f in sorted(dmask.iterdir())][:10]}")

# Check UV
uv_path = duv / f"{stem}_face_uv.npy"
print(f"uv: {uv_path.name} → exists: {uv_path.exists()}")

print("\n=== DONE ===")
