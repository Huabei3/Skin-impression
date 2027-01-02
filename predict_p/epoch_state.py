"""Ordinary formal runs commit one complete epoch before publishing a new best."""
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shutil
import tempfile

import numpy as np
import torch


def seed_epoch(trainer, epoch):
    seed = trainer.config["RANDOM_SEED"] + epoch
    random.seed(seed)
    np.random.seed(seed % 2**32)
    torch.manual_seed(seed)
    # Same independent sampler/worker streams as icme30.paired.
    trainer.train_loader.sampler.generator = torch.Generator().manual_seed(seed)
    trainer.train_loader.generator = torch.Generator().manual_seed(seed + 100000)


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024**2), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_save(obj, path):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        torch.save(obj, tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def publish_best(last, cfg, metrics, trainer):
    best = last.with_name("best_model.pth")
    tmp = best.with_suffix(".pending")
    tmp.unlink(missing_ok=True)
    try:
        os.link(last, tmp)
    except OSError:
        shutil.copyfile(last, tmp)
    os.replace(tmp, best)
    path = Path(cfg["RESULT_DIR"]) / "best_metrics.json"
    payload = dict(metrics, untrained_heads=trainer.untrained_heads, head_coverage=trainer.head_coverage)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def commit_epoch(trainer, epoch, metrics, improved):
    cfg = trainer.config
    path = Path(cfg["CHECKPOINT_DIR"]) / "last.pth"
    if improved:
        metrics = dict(metrics, selected_by="val_pearson_r")
    ck = trainer._checkpoint(epoch, metrics)
    ck.update(formal_epoch=1, is_best=improved,
              best_sha=None if improved else getattr(trainer, "_best_sha", None))
    if not improved and math.isfinite(trainer.best_val_r) and not ck["best_sha"]:
        raise ValueError("No verified best for this run")
    atomic_save(ck, path)
    if improved:
        publish_best(path, cfg, metrics, trainer)
        trainer._best_sha = file_sha(path)


def restore_formal(trainer, ck, path):
    cfg = trainer.config
    if (trainer._reset_feminine_head or ck.get("formal_epoch") != 1
            or path.resolve() != (Path(cfg["CHECKPOINT_DIR"]) / "last.pth").resolve()
            or ck["config"] != cfg):
        raise ValueError("Formal resume requires this run's last.pth and identical configuration")
    if ck["is_best"]:
        if ck["metrics"]["pearson_r"] != ck["best_val_r"] or ck["patience_counter"]:
            raise ValueError("Inconsistent best epoch")
        # Recover if the process died after last.pth was replaced but before best was published.
        publish_best(path, cfg, ck["metrics"], trainer)
        trainer._best_sha = file_sha(path)
    elif math.isfinite(ck["best_val_r"]):
        best = path.with_name("best_model.pth")
        if not ck["best_sha"] or file_sha(best) != ck["best_sha"]:
            raise ValueError("Missing or modified historical best")
        trainer._best_sha = ck["best_sha"]
    trainer.model.load_state_dict(ck["model_state_dict"], strict=True)
    trainer.optimizer.load_state_dict(ck["optimizer_state_dict"])
    if trainer.scheduler is not None:
        trainer.scheduler.load_state_dict(ck["scheduler_state_dict"])
    trainer.start_epoch = int(ck["epoch"]) + 1
    trainer.best_val_r = float(ck["best_val_r"])
    trainer.best_val_loss = float(ck["best_val_loss"])
    trainer.patience_counter = int(ck["patience_counter"])
