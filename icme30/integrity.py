"""Local provenance and atomic checkpoint helpers, including hosts without Git."""

import hashlib, json, os, platform, sys, uuid
from pathlib import Path
import torch
from filelock import FileLock


def code_id():
    base = Path(__file__).resolve().parents[1]
    h = hashlib.sha256()
    for folder in ["icme30", "predict_p"]:
        for p in sorted((base / folder).rglob("*.py")):
            if "output" in p.relative_to(base).parts:
                continue
            h.update(p.relative_to(base).as_posix().encode())
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def runtime():
    return dict(
        python=sys.version,
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        cudnn=torch.backends.cudnn.version(),
        system=platform.platform(),
        device=torch.cuda.get_device_name() if torch.cuda.is_available() else "cpu",
    )


def atomic(path, blob):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(blob)
    tmp.replace(path)


def save_json(path, value):
    atomic(path, json.dumps(value, indent=2, allow_nan=False).encode())


def exclusive(root, name):
    return FileLock(str(root / (name + ".lock")), timeout=0)


def isolate(folder):
    folder.rename(folder.with_name(folder.name + ".interrupted." + uuid.uuid4().hex))


def images(data, keys):
    # Match dataset's extension priority. Inventory is a path/size version.
    h = hashlib.sha256()
    for sub, suffix in [("rendered_face", "_face"), ("rendered_2max", "")]:
        for person in sorted(set(k[:4] for k in keys)):
            folder = data / sub / person
            if folder.is_symlink():
                raise ValueError(folder)
            with os.scandir(folder) as it:
                files = {e.name: e for e in it}
            for k in sorted(x for x in keys if x[:4] == person):
                e = next(
                    (
                        files[k + suffix + ext]
                        for ext in (".png", ".jpg", ".jpeg")
                        if k + suffix + ext in files
                    ),
                    None,
                )
                if (
                    e is None
                    or e.is_symlink()
                    or not e.is_file()
                    or not e.stat().st_size
                ):
                    raise ValueError(f"missing or invalid {sub}/{person}/{k}")
                h.update(f"{sub}/{person}/{e.name} {e.stat().st_size}\n".encode())
    return h.hexdigest()


def snapshot(path):
    blob = path.read_bytes()
    return dict(blob=blob, sha=hashlib.sha256(blob).hexdigest())


def restore(path, saved):
    if hashlib.sha256(saved["blob"]).hexdigest() != saved["sha"]:
        raise ValueError("resume best digest")
    atomic(path, saved["blob"])


def verify_best(path, history, cfg):
    ck = torch.load(path, map_location="cpu", weights_only=False)
    best = max(history, key=lambda v: v["r"])
    if (
        ck["epoch"] != best["epoch"]
        or ck["metrics"]["pearson_r"] != best["r"]
        or ck["best_val_r"] != best["r"]
        or ck["config"] != cfg
        or not all(torch.isfinite(v).all() for v in ck["model_state_dict"].values())
    ):
        raise ValueError("checkpoint differs from curve/config")
