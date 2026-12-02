"""DeepSkin full_v3 (simple_cnn) inference speed benchmark — multi-head 10 attr."""
import torch
import time
import sys
import os

# Ensure predict_p/ is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "deepskin"))

# Must import config before anything that touches it
from predict_p.config import Config

torch.backends.cudnn.benchmark = True
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
INPUT_SIZE = 224
WARMUP = 50
BENCH = 200
BATCH_SIZES = [1, 8, 32, 64]

ATTRS = [f"{i:02d}" for i in range(1, 11)]
ATTR_HEAD_NAMES = [
    "01Preference","02Smoothness","03Firmness","04Whiteness",
    "05Uniformity","06Pore","07Acne","08DarkCircles",
    "09Pigmentation","10Ruddy",
]

OUTPUT_BASE = "/root/autodl-tmp/deepskin/predict_p/output/full_v3_loss_mask/predict_p_{RACE}"
RACES = ["SA", "CA", "AS", "AF"]


def measure_fps(model, face_rgb, global_rgb, warmup=50, bench=200):
    model.eval()
    starter = torch.cuda.Event(enable_timing=True)
    ender = torch.cuda.Event(enable_timing=True)
    with torch.no_grad():
        for _ in range(warmup):
            _ = model(face_rgb, None, global_rgb)
    torch.cuda.synchronize()
    timings = []
    with torch.no_grad():
        for _ in range(bench):
            starter.record()
            _ = model(face_rgb, None, global_rgb)
            ender.record()
            torch.cuda.synchronize()
            timings.append(starter.elapsed_time(ender))
    avg_ms = sum(timings) / len(timings)
    return avg_ms, 1000. / avg_ms, min(timings), max(timings)


def build_model(ckpt_path):
    """Build full_v3 model with simple_cnn + multi-head (all 10 attrs)."""
    cfg = Config.get_config_dict()
    # Override for v3 + simple_cnn + multi-head
    cfg["MODEL_VARIANT"] = "v3"
    cfg["MULTI_HEAD"] = True
    cfg["ATTRIBUTE_HEAD_NAMES"] = list(ATTR_HEAD_NAMES)
    cfg["MODEL"]["face_stream"]["rgb_backbone"] = "simple_cnn"
    cfg["MODEL"]["face_stream"]["rgb_pretrained"] = False
    cfg["MODEL"]["face_stream"]["rgb_feature_dim"] = 256
    cfg["MODEL"]["face_stream"]["freeze_backbone"] = False
    cfg["MODEL"]["global_stream"]["backbone"] = "simple_cnn"
    cfg["MODEL"]["global_stream"]["pretrained"] = False
    cfg["MODEL"]["global_stream"]["feature_dim"] = 256

    from predict_p.models.network import PredictPNetwork
    model = PredictPNetwork(cfg, use_attention=False, model_variant="v3").to(DEVICE)

    ckpt = torch.load(ckpt_path, map_location=DEVICE)
    # Handle wrapped checkpoint
    state = ckpt.get("model_state_dict", ckpt)
    missing, unexpected = model.load_state_dict(state, strict=False)
    if missing:
        print(f"  ⚠ missing keys: {len(missing)} (e.g. {missing[:3]}...)")
    if unexpected:
        print(f"  ⚠ unexpected keys: {len(unexpected)} (e.g. {unexpected[:3]}...)")
    return model


print(f"GPU: {torch.cuda.get_device_name(0)}")
print(f"Input: {INPUT_SIZE}×{INPUT_SIZE}  |  WARMUP={WARMUP}  BENCH={BENCH}")
print(f"Model: Full V3 (FaceStreamV3 + GlobalStream, both simple_cnn) × 10 multi-head")
print("=" * 100)

all_results = {}

for race in RACES:
    ckpt = os.path.join(OUTPUT_BASE.format(RACE=race), "checkpoints", "best_model.pth")
    if not os.path.isfile(ckpt):
        print(f"[{race}] ✗ checkpoint not found: {ckpt}")
        continue

    print(f"\n[{race}] Loading {ckpt} ...")
    model = build_model(ckpt)
    n_p = sum(p.numel() for p in model.parameters())
    print(f"       Params: {n_p/1e6:.2f}M")

    race_results = {}
    for bs in BATCH_SIZES:
        face_rgb = torch.rand(bs, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)
        global_rgb = torch.rand(bs, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)
        avg_ms, fps, mn, mx = measure_fps(model, face_rgb, global_rgb, WARMUP, BENCH)
        vram = torch.cuda.memory_allocated() / 1024**2
        race_results[bs] = (avg_ms, fps, vram)
        print(f"       batch={bs:3d}  |  avg={avg_ms:.2f} ms  |  fps={fps:.1f}  |  min={mn:.2f} ms  |  max={mx:.2f} ms  |  VRAM ≈ {vram:.0f} MiB")
    all_results[race] = race_results
    del model
    torch.cuda.empty_cache()

# ── Summary ──
print("\n" + "=" * 100)
print(f"{'Race':<6} {'bs=1 FPS':>10} {'bs=1 ms':>10} {'bs=8 FPS':>10} {'bs=32 FPS':>10} {'bs=64 FPS':>10}")
print("-" * 70)
for race in RACES:
    if race not in all_results:
        continue
    r = all_results[race]
    print(f"{race:<6} {r[1][1]:>10.1f} {r[1][0]:>10.2f} {r[8][1]:>10.1f} {r[32][1]:>10.1f} {r[64][1]:>10.1f}")

print("\n== DONE ==")
