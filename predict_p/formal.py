"""Protect the independent v3 CLI. Paired D24 has its own run protocol."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re

from filelock import FileLock
from .epoch_state import file_sha
from .gt import resolve_gt


def dump(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def code_id():
    root = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root)
        if rel.parts[0] in ("output", "tests"):
            continue
        h.update(rel.as_posix().encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def prepare(cfg, args):
    if not args.race or not re.fullmatch(r"[a-zA-Z0-9_-]+", args.exp_name or ""):
        raise ValueError("Formal runs need a race and simple --exp-name")
    cfg.update(RACE=args.race, EXPERIMENT=args.exp_name, SPLIT_MODE=args.split_mode,
               CODE_SHA=code_id())
    if cfg.get("LAB_POINT_CSV"):
        cfg["LAB_POINT_SHA"] = file_sha(cfg["LAB_POINT_CSV"])
    if cfg.get("ABLATION_LAB_CENTER") and not cfg.get("LAB_POINT_CSV"):
        raise ValueError("Supply --lab-point-csv for formal Lab Center exports")


@contextmanager
def run_directory(cfg, resume):
    folder = Path(cfg["OUTPUT_DIR"])
    if folder.is_symlink() or folder.parent.is_symlink():
        raise ValueError("Refusing redirected training output")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(folder) + ".lock", timeout=0):
        config_file = folder / "run.json"
        spec = json.loads(json.dumps(cfg, allow_nan=False))
        if resume:
            if (folder/"COMPLETE.json").exists():
                raise FileExistsError("This run is complete")
            if not Path(resume).is_file() or Path(resume).resolve() != (folder/"checkpoints/last.pth").resolve():
                raise ValueError("Resume only this run's checkpoints/last.pth")
            if json.loads(config_file.read_text(encoding="utf-8")) != spec:
                raise ValueError("Resume configuration or code changed")
        else:
            folder.mkdir(exist_ok=False)
            dump(config_file, spec)
        yield folder


def verify_data(cfg, loaders, *, resume=False):
    # Hash files actually chosen by the dataset, including PNG/JPG precedence.
    h = hashlib.sha256()
    seen = set()
    masks = {}
    splits = {}
    for label, loader in zip(("train", "val", "test"), loaders):
        keys = []
        for item in loader.dataset.data_items:
            key = item["original_name"]
            if key in seen:
                raise ValueError(f"Duplicate or overlapping sample: {key}")
            seen.add(key)
            keys.append(key)
            h.update(f"{label}/{key}\n".encode())
            for field in ("face_rgb_path", "global_rgb_path", "mask_path"):
                if field == "mask_path" and not cfg.get("PRIOR_SKIN_MASK_POOL"):
                    continue
                path = item.get(field)
                if not path:
                    raise ValueError(f"{key}: missing {field}")
                if field == "mask_path":
                    if path not in masks:
                        from .data.dataset import read_required_mask
                        read_required_mask(item, cfg["MASK_ROOT"])
                        masks[path] = file_sha(path)
                    digest = masks[path]
                else:
                    digest = file_sha(path)
                h.update(f"{field}:{path}:{digest}\n".encode())
        if not keys:
            raise ValueError(f"Empty {label} split")
        splits[label] = keys
    spec = dict(sha256=h.hexdigest(), splits=splits, mask_files=len(masks))
    if cfg.get("LOCKED_EVAL_ONLY"):
        if cfg["DATA_SHA"] != spec["sha256"]:
            raise ValueError("Evaluation dataset or split changed")
    else:
        path = Path(cfg["OUTPUT_DIR"])/"data.json"
        if resume:
            if json.loads(path.read_text(encoding="utf-8")) != spec:
                raise ValueError("Resume dataset or split changed")
        else:
            dump(path, spec)
        cfg["DATA_SHA"] = spec["sha256"]


def finish(cfg, folder, trainer):
    best = folder/"checkpoints/best_model.pth"
    if file_sha(best) != trainer._best_sha:
        raise ValueError("Best changed")
    files = [folder/"run.json", folder/"data.json", folder/"results/TRAINING_DONE.json",
             folder/"results/test_metrics.json", best]
    resolve_gt(cfg, attributes=cfg["ATTRIBUTE_GT_DIR"], formal=True)
    dump(folder/"COMPLETE.json", {str(p.relative_to(folder).as_posix()):file_sha(p) for p in files})


def verify_eval(path, cfg):
    folder = path.parent.parent
    if Path(cfg["OUTPUT_DIR"]).resolve() != folder:
        raise ValueError("Checkpoint outside the declared training directory")
    signed = json.loads((folder/"COMPLETE.json").read_text(encoding="utf-8"))
    for name in ("run.json", "data.json", "results/TRAINING_DONE.json", "results/test_metrics.json",
                 "checkpoints/best_model.pth"):
        if signed[name] != file_sha(folder/name):
            raise ValueError(f"Changed training artifact: {name}")
    if cfg["CODE_SHA"] != code_id():
        raise ValueError("Evaluation code changed")
    if cfg.get("LAB_POINT_CSV") and cfg["LAB_POINT_SHA"] != file_sha(cfg["LAB_POINT_CSV"]):
        raise ValueError("Lab points changed")
