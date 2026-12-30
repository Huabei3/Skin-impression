"""LUT-only input verification, pairing, score prediction and offline evaluation."""

import argparse, hashlib, json, re, shutil
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image
from .metadata import race, unique, COUNTS

ROOT = Path("/root/autodl-tmp/dataset700_lut")
BASE = Path("predict_p/output/ICME_ablation_full_v3_loss_mask")


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check(predicate, detail):
    if not predicate:
        raise ValueError(detail)


def paths(r, root=ROOT):
    k = r.ImageKey
    if r.Dataset == "CFD":
        stem = Path(r.source).stem
        check(
            re.fullmatch(r"CFD-[ABLW][FM]-\d{3}-\d{2,3}-N", stem)
            and stem[4:10] == r.identity
            and r.raw == r.identity[:2]
            and k == stem.lower().replace("-", "_"),
            k,
        )
        base = root / "1.CFD"
        full = base / r.identity / (stem + ".jpg")
        mask = base / "mask" / (stem + "-mask.png")
    else:
        check(
            re.fullmatch(r"\d{3}", r.identity) and k == "lds_" + r.identity + "_03", k
        )
        stem = k[4:]
        base = root / "2.LDS"
        full = base / "neutral_front/neutral_front" / (stem + ".jpg")
        mask = None
    check(
        race(r.Dataset, r.raw) == r.race
        and full.relative_to(root).as_posix() == r.source,
        k,
    )
    return full, base / "face" / (stem + "-face.png"), mask


def pair(
    r, write=False, root=ROOT, annotations=Path("/root/autodl-tmp/cfd/Images/CFD")
):
    full, face, mask = paths(r, root)
    for p in (full, face, mask):
        if p:
            check(p.resolve() == p.absolute(), p)
    check(digest(full) == r.sha256, full)
    im = Image.open(full).convert("RGB")
    x, y, w, h = [int(getattr(r, t)) for t in "xywh"]
    check(
        w == h
        and w > 0
        and min(x, y) >= 0
        and x + w <= im.width
        and y + h <= im.height,
        full,
    )
    crop = im.crop((x, y, x + w, y + h))
    if mask:
        src = annotations / r.identity / mask.name
        m = Image.open(src)
        check(m.size == im.size and m.convert("L").getbbox(), src)
        if write and not mask.exists():
            mask.parent.mkdir(exist_ok=True)
            with mask.open("xb") as f:
                f.write(src.read_bytes())
        check(digest(mask) == digest(src), mask)
    if write and not face.exists():
        face.parent.mkdir(exist_ok=True)
        with face.open("xb") as f:
            crop.save(f, format="PNG")
    check(np.array_equal(np.asarray(Image.open(face)), np.asarray(crop)), face)
    return dict(
        global_path=str(full),
        face_path=str(face),
        mask_path=str(mask or ""),
        face_sha=digest(face),
        mask_sha=digest(mask) if mask else "",
        mask_source=str(src) if mask else "",
    )


def verify(df, out=None, write=False):
    unique(df, "ImageKey")
    unique(df, ["Dataset", "identity"])
    rows = []
    bad = []
    for r in df.itertuples(index=False):
        try:
            data = pair(r, write)
            for k, v in data.items():
                if hasattr(r, k):
                    check(getattr(r, k) == v, k)
            rows.append({**r._asdict(), **data})
        except Exception as e:
            bad.append([r.ImageKey, str(e)])
    if out:
        pd.DataFrame(bad, columns=["ImageKey", "reason"]).to_csv(
            out / "rejects.csv", index=False
        )
    check(not bad, bad[:10])
    return pd.DataFrame(rows)


def model_for(group, device):
    import torch
    from predict_p.models.network import create_model
    from predict_p.test_only import _apply_model_variant_overrides

    folder = BASE / ("predict_p_" + group)
    path = folder / "checkpoints/best_model.pth"
    metrics = json.loads((folder / "results/best_metrics.json").read_text())
    for head in ["01Preference"] + (["02Attractiveness"] if group == "AS" else []):
        check(
            metrics["head_coverage"][head] > 0
            and head not in metrics["untrained_heads"],
            head,
        )
    d = torch.load(path, map_location="cpu", weights_only=False)
    cfg = d["config"]
    check(
        cfg["MODEL_NAME"] == "predict_p_" + group and cfg["MODEL_VARIANT"] == "v3", path
    )
    check(
        not any(
            cfg.get(k)
            for k in "ABLATION_STAT_STREAM PRIOR_SKIN_MASK_POOL PRIOR_ILLUMINANT_FILM PRIOR_COLOR_RESIDUAL ABLATION_LAB_VEC ABLATION_LAB_CENTER ABLATION_FACE_ONLY".split()
        )
        and str(cfg.get("PRIOR_COLOR_ADAPTER", "none")).lower() == "none",
        path,
    )
    check(
        tuple(cfg["FACE_INPUT_SIZE"]) == (224, 224)
        and cfg.get("IMAGE_RESIZE_MODE", "pad") == "pad",
        path,
    )
    cfg["MODEL"]["face_stream"]["rgb_pretrained"] = False
    cfg["MODEL"]["global_stream"]["pretrained"] = False
    _apply_model_variant_overrides(cfg)
    model = create_model(cfg, model_variant="v3")
    model.load_state_dict(d["model_state_dict"], strict=True)
    check(
        len(model.attribute_names) == 10
        and "01Preference" in model.attribute_names
        and hasattr(model, "fusion"),
        path,
    )
    return model.float().eval().to(device), cfg, path


def tensor(p):
    from torchvision.transforms.functional import normalize, to_tensor
    from predict_p.data.dataset import _resize_keep_aspect

    return normalize(
        to_tensor(_resize_keep_aspect(Image.open(p).convert("RGB"), (224, 224))),
        [0.485, 0.456, 0.406],
        [0.229, 0.224, 0.225],
    )


def measures(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    check(np.isfinite([x, y]).all() and np.mean(y) != 0, "invalid inputs")
    denom = (x @ x) * (y @ y)
    return dict(
        STRESS=100 * np.sqrt(max(0, 1 - (x @ y) ** 2 / denom)) if denom else None,
        CV=100 * np.sqrt(np.mean((x - y) ** 2)) / y.mean(),
        r=np.corrcoef(x, y)[0, 1] if np.ptp(x) and np.ptp(y) else None,
        issue=(
            "constant or zero denominator"
            if not denom or not np.ptp(x) or not np.ptp(y)
            else ""
        ),
    )


def coverage(d):
    unique(d, "ImageKey")
    for r in d.itertuples():
        paths(r)
    check(
        len(d) == 699
        and d[d.Dataset == "CFD"].race.value_counts().to_dict() == COUNTS
        and d[d.Dataset == "LDS"].race.value_counts().to_dict()
        == {"AS": 9, "AF": 13, "SA": 10, "CA": 69, "": 1},
        "counts",
    )


def main():
    a = argparse.ArgumentParser()
    a.add_argument("action", choices=["prepare", "check", "predict", "metrics"])
    a.add_argument("table")
    a.add_argument("out", type=Path)
    a.add_argument("--mos")
    args = a.parse_args()
    out = args.out
    out.mkdir()
    df = pd.read_csv(args.table, dtype=str, keep_default_na=False)
    coverage(df)
    if args.action == "metrics":
        m = unique(pd.read_csv(args.mos), "ImageKey")
        check(set(m.index) == set(df.ImageKey), "MOS keys")
        df = df.join(m, on="ImageKey")
        check((df.p.eq("") == df.race.eq("")).all(), "coverage")
        for r in df.itertuples():
            if r.race:
                check(
                    Path(r.checkpoint)
                    .as_posix()
                    .endswith(f"/predict_p_{r.race}/checkpoints/best_model.pth")
                    and re.fullmatch("[0-9a-f]{64}", r.checkpoint_sha),
                    r.ImageKey,
                )
        df["p"] = pd.to_numeric(df.p)
        check(df.p.notna().sum() == 698, "invalid p")
        check(df.p.dropna().between(0, 1).all(), "range")
        df["mapped"] = 1 + 5 * df.p
        rows = []
        for g, t in [
            *df.groupby(["Dataset", "race"]),
            *df.groupby("Dataset"),
            ("combined", df),
        ]:
            v = t[t.race != ""]
            for col in ("mapped", "p"):
                rows.append(
                    dict(
                        group="/".join(g) if isinstance(g, tuple) else g,
                        scale=col,
                        total=len(t),
                        n=len(v),
                        **(
                            measures(v[col], v.MOS) if len(v) else dict(issue="pending")
                        ),
                    )
                )
        df.to_csv(out / "images.csv", index=False)
        pd.DataFrame(rows).to_excel(out / "metrics.xlsx", index=False)
        return
    df = verify(df, out, args.action == "prepare")
    if args.action != "prepare":
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
        df["model_version"] = "full_v3_loss_mask"
        df["p"] = np.nan
        for ds in ["CFD", "LDS"]:
            for g in COUNTS:
                model, cfg, path = model_for(g, device)
                ids = df.index[(df.Dataset == ds) & (df.race == g)]
                df.loc[ids, "checkpoint"] = str(path.resolve())
                df.loc[ids, "checkpoint_sha"] = digest(path)
                if args.action == "check":
                    continue
                with torch.inference_mode():
                    for i in range(0, len(ids), 16):
                        j = ids[i : i + 16]
                        f, b = [
                            torch.stack([tensor(p) for p in df.loc[j, col]]).to(device)
                            for col in ("face_path", "global_path")
                        ]
                        logits = model(f, None, b)
                        df.loc[j, "p"] = (
                            logits[:, model.attribute_names.index("01Preference")]
                            .sigmoid()
                            .cpu()
                            .numpy()
                        )
        if args.action == "predict":
            check(df.p.between(0, 1).sum() == 698, "invalid scores")
            df[df.Dataset == "CFD"].to_csv(out / "cfd.csv", index=False)
        df.groupby(["Dataset", "race", "status"]).p.agg(["size", "count"]).to_csv(
            out / "mapping.csv"
        )
    df.to_csv(out / "pairs.csv", index=False)


if __name__ == "__main__":
    main()
