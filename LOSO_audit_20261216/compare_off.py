"""Run from the audit folder with python -B compare_off.py [candidate repository].
Use a fixed CPU batch and a diagnostic loss. This does not run the LOSO trainer.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CLOUD = ROOT / "baseline"
DEFAULT = Path("D:/work/VIVOSkinExpe/deepskin_icme")


def digest(t):
    x = t.detach().cpu().contiguous()
    h = hashlib.sha256(str((tuple(x.shape), x.dtype)).encode())
    h.update(x.numpy().tobytes())
    return h.hexdigest()


def sample(repo, mode):
    sys.path.insert(0, str(repo))
    import torch
    from predict_p.config import Config
    from predict_p.models import network
    if not Path(network.__file__).resolve().is_relative_to(repo.resolve()):
        raise RuntimeError("Wrong import root")
    torch.set_num_threads(1)
    results = {}
    for delta in (False, True):
        cfg = Config.get_config_dict()
        cfg.update(MODEL_VARIANT="v3", MULTI_HEAD=True, NAN_HANDLING="loss_mask",
                   ATTRIBUTE_HEAD_NAMES="01Preference 02Attractiveness 03Feminine 04Cooperative 05Youth 06Healthy 07Fidelity 08Harmony 09Fair 10Ruddy".split())
        cfg["MODEL"]["face_stream"].update(rgb_backbone="simple_cnn", rgb_pretrained=False)
        cfg["MODEL"]["global_stream"].update(backbone="simple_cnn", pretrained=False)
        if delta:
            cfg.update(ABLATION_LAB_VEC=True, ABLATION_LAB_CENTER=True, ABLATION_DELTA_LAB=True,
                       LAB_DELTA_CHANNELS="Lab", LAB_DELTA_SCALE="2,8,10")
        if mode == "off":
            cfg.update(PRIOR_COLOR_ADAPTER="none", PRIOR_SKIN_POOL="none", PRIOR_ILLUM_FILM=False)
        if mode == "on":
            cfg.update(PRIOR_COLOR_ADAPTER="cat16", PRIOR_SKIN_POOL="mask", PRIOR_ILLUM_FILM=True)
        g = torch.Generator().manual_seed(73)
        face, scene = torch.randn(2, 2, 3, 224, 224, generator=g)
        stats = torch.rand(2, 11, generator=g)
        lab = torch.rand(2, 3, generator=g) if delta else None
        torch.manual_seed(666)
        m = network.create_model(cfg, model_variant="v3")
        r = {"rng_init": digest(torch.get_rng_state()),
             "init": [(k, digest(v)) for k,v in m.state_dict().items()]}
        opt = torch.optim.SGD(m.parameters(), lr=1e-4)
        for phase in ("eval", "train", "after"):
            m.train(phase == "train")
            with torch.set_grad_enabled(m.training):
                y = m(face, None, scene, stat_features=stats, lab_point=lab)
                ys = y if isinstance(y, tuple) else (y,)
                if len(ys) != 1 + int(delta) or not all(t.isfinite().all() for t in ys):
                    raise ValueError("unexpected output")
                r[phase] = [digest(t) for t in ys]
                if m.training:
                    loss = sum(t.square().mean() for t in ys)
                    loss.backward()
                    r["gradient"] = [(k,digest(p.grad) if p.grad is not None else None)
                                     for k,p in m.named_parameters()]
                    opt.step()
                    r["updated"] = [(k,digest(v)) for k,v in m.state_dict().items()]
        r["rng_end"] = digest(torch.get_rng_state())
        results["delta_lab" if delta else "lossmask"] = {
            k: hashlib.sha256(json.dumps(v).encode()).hexdigest() for k,v in r.items()}
    print(json.dumps(results))


def compare(repo):
    for k, expected in json.loads((ROOT / "sha256.json").read_text()).items():
        if hashlib.sha256((CLOUD/k).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f"Baseline changed: {k}")
    def run(path, mode):
        raw = subprocess.check_output([sys.executable, "-B", __file__, "--worker", str(path), mode])
        return json.loads(raw.splitlines()[-1])
    baseline = run(CLOUD, "absent")
    for mode in ("absent", "off"):
        test = run(repo, mode)
        for scenario, values in baseline.items():
            changed = [k for k, v in values.items() if test[scenario].get(k) != v]
            if changed:
                raise RuntimeError((scenario, mode, changed))
            print("PASS", scenario, mode, *values)
    print("CPU diagnostic only. No dataset, LOSO loss, CUDA or resume.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        sample(Path(sys.argv[2]), sys.argv[3])
    else:
        compare(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT)
