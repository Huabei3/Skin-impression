"""GPU inference speed benchmark — offline fallback for no internet access.

Models created with direct class instantiation (random/offline weights).
Forward pass architecture + compute FLOPs are identical regardless of weight values.
"""
import torch
import time
import sys
sys.path.insert(0, "/root/autodl-tmp/iqa_pytorch_train")

torch.backends.cudnn.benchmark = True
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
INPUT_SIZE = 224
WARMUP = 50
BENCH = 200

results = {}

# ── Helpers ─────────────────────────────────────────────────────────
def measure_fps(model, tensor, warmup=50, bench=200):
    model.eval()
    s = torch.cuda.Event(enable_timing=True)
    e = torch.cuda.Event(enable_timing=True)
    with torch.no_grad():
        for _ in range(warmup):
            _ = model(tensor)
    torch.cuda.synchronize()
    timings = []
    with torch.no_grad():
        for _ in range(bench):
            s.record()
            _ = model(tensor)
            e.record()
            torch.cuda.synchronize()
            timings.append(s.elapsed_time(e))
    avg_ms = sum(timings) / len(timings)
    return avg_ms, 1000. / avg_ms, min(timings), max(timings)


# ── MANIQA ──────────────────────────────────────────────────────────
print("[MANIQA] Creating model ...")
try:
    from pyiqa.archs.maniqa_arch import MANIQA
    model = MANIQA(pretrained=False, pretrained_model_path=None, test_sample=1, img_size=INPUT_SIZE).to(DEVICE).eval()
    n_p = sum(p.numel() for p in model.parameters())
    print(f"         Created | Params: {n_p/1e6:.1f}M")

    # MANIQA forward expects [B,3,H,W], returns (score, [tab_feats]) or just score
    dummy = torch.rand(1, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)
    with torch.no_grad():
        out = model(dummy)
        if isinstance(out, tuple):
            out = out[0]
    print(f"         Output shape: {out.shape}")

    avg_ms, fps, mn, mx = measure_fps(model, dummy, WARMUP, BENCH)
    results["MANIQA"] = (avg_ms, fps, n_p)
    print(f"         Avg: {avg_ms:.2f} ms | {fps:.1f} FPS | VRAM: ~{torch.cuda.memory_allocated()/1024**2:.0f} MiB\n")
    del model; torch.cuda.empty_cache()
except Exception as e:
    print(f"         ✗ FAILED: {e}\n")


# ── NIMA ────────────────────────────────────────────────────────────
print("[NIMA] Creating model ...")
try:
    from pyiqa.archs.nima_arch import NIMA
    model = NIMA(base_model_name='vgg16', pretrained=True, pretrained_model_path=None).to(DEVICE).eval()
    n_p = sum(p.numel() for p in model.parameters())
    print(f"         Created | Params: {n_p/1e6:.1f}M")
    dummy = torch.rand(1, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)
    with torch.no_grad():
        out = model(dummy)
    print(f"         Output shape: {out.shape}")
    avg_ms, fps, mn, mx = measure_fps(model, dummy, WARMUP, BENCH)
    results["NIMA"] = (avg_ms, fps, n_p)
    print(f"         Avg: {avg_ms:.2f} ms | {fps:.1f} FPS | VRAM: ~{torch.cuda.memory_allocated()/1024**2:.0f} MiB\n")
    del model; torch.cuda.empty_cache()
except Exception as e:
    print(f"         ✗ FAILED: {e}\n")


# ── TOPIQ_NR_Face (CFANet) ──────────────────────────────────────────
print("[TOPIQ_NR_Face] Creating model ...")
try:
    from pyiqa.archs.topiq_arch import CFANet
    model = CFANet(
        semantic_model_name='resnet50',
        model_name='cfanet_nr_koniq_res50',
        pretrained=False,
        pretrained_model_path=None,
        use_ref=False,
        test_img_size=INPUT_SIZE,
        num_crop=1,
        align_crop_face=False,
    ).to(DEVICE).eval()
    n_p = sum(p.numel() for p in model.parameters())
    print(f"         Created | Params: {n_p/1e6:.1f}M")
    dummy = torch.rand(1, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)
    with torch.no_grad():
        out = model(dummy)
    print(f"         Output shape: {out.shape}")
    avg_ms, fps, mn, mx = measure_fps(model, dummy, WARMUP, BENCH)
    results["TOPIQ_NR_Face"] = (avg_ms, fps, n_p)
    print(f"         Avg: {avg_ms:.2f} ms | {fps:.1f} FPS | VRAM: ~{torch.cuda.memory_allocated()/1024**2:.0f} MiB\n")
    del model; torch.cuda.empty_cache()
except Exception as e:
    print(f"         ✗ FAILED: {e}\n")


# ── TReS ────────────────────────────────────────────────────────────
print("[TReS] Creating model ...")
try:
    from pyiqa.archs.tres_arch import TReS
    model = TReS(
        network='resnet50',
        train_dataset='koniq',
        test_sample=1,
        pretrained=False,
        pretrained_model_path=None,
    ).to(DEVICE).eval()
    n_p = sum(p.numel() for p in model.parameters())
    print(f"         Created | Params: {n_p/1e6:.1f}M")
    dummy = torch.rand(1, 3, INPUT_SIZE, INPUT_SIZE).to(DEVICE)
    with torch.no_grad():
        out = model(dummy)
    print(f"         Output shape: {out.shape}")
    avg_ms, fps, mn, mx = measure_fps(model, dummy, WARMUP, BENCH)
    results["TReS"] = (avg_ms, fps, n_p)
    print(f"         Avg: {avg_ms:.2f} ms | {fps:.1f} FPS | VRAM: ~{torch.cuda.memory_allocated()/1024**2:.0f} MiB\n")
    del model; torch.cuda.empty_cache()
except Exception as e:
    print(f"         ✗ FAILED: {e}\n")


# ── Summary ─────────────────────────────────────────────────────────
print("=" * 85)
print(f"{'Model':<18} {'Params':>9} {'Avg(ms)':>9} {'FPS':>9} {'vs STIM':>12} {'vs MANIQA':>12}")
print("=" * 85)
print(f"{'STIM-CNN (cited)':<18} {'—':>9} {'2.50':>9} {'398.0':>9} {'1.0x':>12} {'110.6x':>12}")
print(f"{'MANIQA (cited)':<18} {'—':>9} {'277.8':>9} {'3.6':>9} {'—':>12} {'1.0x':>12}")
print("-" * 85)
for name, (ms, fps, params) in results.items():
    vs_stim = f"{fps/398.0:.2f}x" if fps > 0 else "N/A"
    vs_maniqa = f"{fps/3.6:.1f}x" if fps > 0 else "N/A"
    print(f"{name:<18} {params/1e6:>8.1f}M {ms:>9.2f} {fps:>9.1f} {vs_stim:>12} {vs_maniqa:>12}")
print("=" * 85)
print(f"\n  GPU: {torch.cuda.get_device_name(0)}  |  Input: {INPUT_SIZE}x{INPUT_SIZE}  |  WARMUP={WARMUP} BENCH={BENCH}")
