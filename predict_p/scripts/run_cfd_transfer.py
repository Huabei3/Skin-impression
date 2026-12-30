"""Explicit opt-in runner. All target features are recomputed from verified LUT inputs."""

import argparse, sys, random, time, json, platform, hashlib, subprocess, re, copy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import pandas as pd
import numpy as np
import torch
from icme30.metadata import RACES, COUNTS, unique
from icme30.lut import BASE, ROOT, check, verify, model_for, tensor, digest
from predict_p.transfer.methods import METHODS, SUP, DOMAIN, fit, features

OUTPUT = Path("predict_p/output_transfer")
NAMES = {m: f"ICME_XD_E{i:02}_{m}_v3" for i, m in enumerate(METHODS)}


def parser():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--method", choices=METHODS + ["head", "source", "mean", "lab"])
    g.add_argument("--suite", choices=["ten"])
    g = p.add_mutually_exclusive_group(required=True)
    for flag in ["plan", "dry-run", "run"]:
        g.add_argument("--" + flag, action="store_true")
    p.add_argument("--race-ckpt", choices=RACES, default="AS")
    p.add_argument("--cfd-nations")
    p.add_argument("--source-exp", choices=[BASE.name], default=BASE.name)
    p.add_argument("--data-root", type=Path, default=ROOT.parent)
    for key, path in [
        ("cfd", ROOT / "1.CFD"),
        ("face", ROOT / "1.CFD/face"),
        ("mask", ROOT / "1.CFD/mask"),
    ]:
        p.add_argument("--" + key + "-root", type=Path, default=path)
    p.add_argument(
        "--pairs", type=Path, default=ROOT.parent / "lut30/prepare/pairs.csv"
    )
    p.add_argument("--labels", type=Path)
    p.add_argument("--reference", type=Path)
    p.add_argument("--image-version", choices=["lut"], default="lut")
    p.add_argument(
        "--target", choices=["Emma_MOS", "CFD_Attractive_mean"], default="Emma_MOS"
    )
    p.add_argument("--seed", type=int, default=666)
    p.add_argument("--folds", type=int, choices=[5], default=5)
    p.add_argument("--fold", type=int, choices=range(5))
    p.add_argument("--exp-name")
    p.add_argument("--shots", choices=["0", "8", "16", "32", "64", "all"])
    p.add_argument("--steps", type=int, default=20)
    p.add_argument("--weight", type=float, default=1.0)
    p.add_argument(
        "--feature", choices=["face", "global", "fused", "score"], default="fused"
    )
    p.add_argument("--scope", choices=["face", "global", "both"], default="both")
    p.add_argument("--gap", type=float, default=0)
    p.add_argument("--alpha", type=float, default=1.0)
    for k in ("rank-only", "within", "linear", "tail"):
        p.add_argument("--" + k, action="store_true")
    return p


def tasks(a):
    check(a.steps > 0 and a.alpha > 0 and a.gap >= 0, "hyperparameters")
    check(not a.cfd_nations or RACES[a.race_ckpt] == a.cfd_nations, "race mismatch")
    if a.exp_name:
        check(
            a.method
            and re.fullmatch("[A-Za-z0-9_-]+", a.exp_name)
            and a.exp_name not in [n for m, n in NAMES.items() if a.method != m],
            "invalid name",
        )
    for m in METHODS + ["mean", "lab", "head", "source"] if a.suite else [a.method]:
        budgets = (
            (["8"] if m in ("probe", "mean", "lab") else []) + ["16", "32", "64", "all"]
            if m in SUP
            else ["0"]
        )
        if a.shots is not None and (not a.suite or m in SUP):
            if a.suite and a.shots not in budgets:
                continue
            check(a.shots in budgets, m)
            budgets = [a.shots]
        for s in budgets if a.suite or a.shots else [budgets[-1]]:
            for f in range(5) if a.fold is None else [a.fold]:
                yield m, s, f, a.exp_name or NAMES.get(m, "ICME_XD_control_" + m)
                if a.suite and m == "multitask":
                    yield m, s, f, "ICME_XD_control_aux0"


def partition(d, seed, fold, shots):
    from sklearn.model_selection import StratifiedKFold

    unique(d, "identity")
    unique(d, "ImageKey")
    d = d.sort_values("identity").reset_index(drop=True)
    pool, test = list(
        StratifiedKFold(5, shuffle=True, random_state=seed).split(d, d.raw)
    )[fold]
    g = np.random.default_rng(seed + fold)
    order = []
    for _, v in d.iloc[pool].groupby("raw"):
        order.extend(
            ((j + 0.5) / len(v), i) for j, i in enumerate(g.permutation(v.index))
        )
    ids = [i for _, i in sorted(order)]
    k = len(ids) if shots == "all" else int(shots)
    check(k <= len(ids), "budget")
    d["role"] = "unused"
    d.loc[test, "role"] = "test"
    d.loc[ids[:k] if k else ids, "role"] = "train" if k else "adapt"
    d["visible"] = d.role.eq("train")
    d["fold"] = fold
    return d


def source_data(cfg, path):
    from predict_p.data.dataset import create_data_loaders

    expected = pd.read_excel(path.parents[1] / "split_result.xlsx")
    expected = expected[expected.Set.str.lower() == "train"].original_name
    ds = create_data_loaders(dict(cfg, SPLIT_EXPORT_PATH=None))[0].dataset
    scenes = {}
    names = []
    for i, r in enumerate(ds.data_items):
        name = r["original_name"]
        names.append(name)
        check(r["face_rgb_path"] != r["global_rgb_path"], name)
        scenes.setdefault(name[:-3], []).append(i)
    check(
        len(set(names)) == len(names) == len(expected) and set(names) == set(expected),
        "source split mismatch",
    )
    return ds, scenes, names


def source_batch(data, device):
    ds, scenes, _ = data

    def sample():
        items = [ds[random.choice(scenes[k])] for k in random.sample(list(scenes), 16)]

        def stack(k):
            return torch.stack([x[k] for x in items]).to(device)

        return (
            (stack("face_rgb"), stack("global_rgb")),
            stack("attribute_scores")[:, 0],
            stack("attribute_mask")[:, 0],
        )

    return sample


def labels_for(a, d):
    if not a.labels:
        return None
    t = pd.read_csv(a.labels)
    t = unique(t[t.Dataset == "CFD"], "ImageKey")
    check(len(t) == 597, "CFD labels")
    v = t.loc[d.ImageKey]
    check(
        (v.CFD_Model.values == d.identity.values).all()
        and (v.CFD_Group.values == d.raw.values).all(),
        "label identity",
    )
    for col, lo, hi in [
        ("Emma_MOS", 1, 6),
        ("CFD_Attractive_mean", 1, 7),
        ("Emma_PositiveRate", 0, 1),
    ]:
        check(v[col].between(lo, hi).all(), col)
    return t


def lab_features(frame):
    from PIL import Image
    from skimage.color import rgb2lab

    def one(r):
        mask = np.asarray(Image.open(r.mask_path).convert("L")) > 0
        pixels = np.asarray(Image.open(r.global_path).convert("RGB"))[mask]
        return rgb2lab(pixels).mean(0)

    return torch.tensor(
        np.stack([one(r) for r in frame.itertuples()]), dtype=torch.float32
    )


def run(a, job, split, model, path, labels, src, device):
    m, s, f, name = job
    settings = dict(
        vars(a),
        method=m,
        fold=f,
        shots=s,
        weight=0 if name == "ICME_XD_control_aux0" else a.weight,
    )
    sig = hashlib.sha256(
        json.dumps(settings, sort_keys=True, default=str).encode()
    ).hexdigest()[:12]
    folder = OUTPUT / name / f"{a.race_ckpt}_{a.target}_lut_{m}_{s}_{a.seed}_{f}_{sig}"
    folder.mkdir(parents=True)
    start = time.time()

    from icme30.integrity import code_id
    import shutil

    def git(*args):
        if not shutil.which("git"):
            return ""
        return subprocess.run(
            ["git", *args], capture_output=True, text=True
        ).stdout.strip()

    meta = dict(
        settings=settings,
        code=code_id(),
        command=sys.argv,
        git=git("rev-parse", "HEAD"),
        changes=git("status", "--short"),
        torch=torch.__version__,
        python=platform.python_version(),
        device=device,
        checkpoint=digest(path),
        pairs=digest(a.pairs),
        labels=digest(a.labels) if a.labels else None,
        status="running",
        uses_target=m in SUP,
        uses_domain=m in DOMAIN and m != "source",
    )

    def save():
        meta["seconds"] = time.time() - start
        (folder / "manifest.json").write_text(json.dumps(meta, default=str, indent=2))

    save()
    try:
        random.seed(a.seed)
        np.random.seed(a.seed)
        torch.manual_seed(a.seed)
        split.to_csv(folder / "splits.csv", index=False)
        pd.DataFrame(columns=["ImageKey", "reason"]).to_csv(
            folder / "rejects.csv", index=False
        )
        if src:
            pd.Series(src[2], name="original_name").to_csv(
                folder / "source_verified.csv", index=False
            )
        train = split[split.role.isin(["train", "adapt"])]
        test = split[split.role == "test"].copy()

        def images(t):
            return tuple(
                torch.stack([tensor(p) for p in t[col]])
                for col in ("face_path", "global_path")
            )

        tr, te = images(train), images(test)
        aux = "Emma_MOS" if a.target != "Emma_MOS" else "CFD_Attractive_mean"
        y = (
            torch.tensor(
                labels.loc[train.ImageKey, [a.target, aux]].values, dtype=torch.float32
            )
            if m in SUP
            else None
        )
        if y is not None and m != "multitask":
            y = y[:, :1]
        groups = (
            torch.tensor(pd.factorize(train.raw)[0], device=device)
            if a.within
            else None
        )
        fitted = copy.deepcopy(model)
        raw, h = fit(
            fitted,
            m,
            tr,
            te,
            y,
            source=source_batch(src, device) if src else None,
            steps=a.steps,
            weight=settings["weight"],
            kind=a.feature,
            scope=a.scope,
            gap=a.gap,
            groups=groups,
            rank_only=a.rank_only,
            linear=a.linear and m == "probe",
            alpha=a.alpha,
            lab=(lab_features(train), lab_features(test)) if m == "lab" else None,
            tail=a.tail,
        )
        check(torch.isfinite(raw).all(), "nonfinite")
        pd.DataFrame(h or [dict(stage="no optimizer")]).to_csv(
            folder / "history.csv", index=False
        )
        test["raw_output"] = raw.cpu().numpy()
        test["prediction"] = (
            test.raw_output
            if m in SUP
            else 1 + (5 if a.target == "Emma_MOS" else 6) * test.raw_output
        )
        if m == "zero" and a.race_ckpt == "AS":
            with torch.no_grad():
                test["source02"] = (
                    torch.cat(
                        [
                            features(
                                fitted, tuple(z[i : i + 16].to(device) for z in te)
                            )[2][
                                :, model.attribute_names.index("02Attractiveness")
                            ].sigmoid()
                            for i in range(0, len(test), 16)
                        ]
                    )
                    .cpu()
                    .numpy()
                )
        if labels is not None:
            for col in [a.target, aux, "Emma_PositiveRate"]:
                test[col] = labels.loc[test.ImageKey, col].values
        test = test.assign(
            seed=a.seed,
            method="aux0" if name.endswith("aux0") else m,
            shots=s,
            target=a.target,
            version="lut",
        )
        test.to_csv(folder / "predictions.csv", index=False)
        if m == "zero" and a.reference:
            ref = unique(pd.read_csv(a.reference), "ImageKey").loc[test.ImageKey]
            check(
                (ref.sha256.values == test.sha256.values).all()
                and (ref.checkpoint_sha == meta["checkpoint"]).all(),
                "reference fingerprint",
            )
            diff = np.abs(ref.p.values - test.raw_output.values)
            meta.update(
                reference=digest(a.reference),
                max_error=float(diff.max()),
                different=test.ImageKey[diff > 1e-5].tolist(),
            )
            check(diff.max() <= 1e-5, "E00 differs")
        elif m == "zero":
            meta["reference"] = "pending"
        meta["artifacts"] = {f.name: digest(f) for f in folder.glob("*.csv")}
        meta["status"] = "complete"
    except Exception as e:
        meta.update(status="failed", reason=str(e))
        raise
    finally:
        save()


def main():
    a = parser().parse_args()
    jobs = list(tasks(a))
    if a.plan:
        for j in jobs:
            print(*j)
        print("tasks", len(jobs))
        return
    check(
        (a.data_root, a.cfd_root, a.face_root, a.mask_root)
        == (ROOT.parent, ROOT / "1.CFD", ROOT / "1.CFD/face", ROOT / "1.CFD/mask"),
        "LUT paths only",
    )
    g = a.race_ckpt
    device = "cuda" if torch.cuda.is_available() and a.run else "cpu"
    problems = []
    labels = src = None
    try:
        table = pd.read_csv(a.pairs, dtype=str, keep_default_na=False)
        d = table[table.Dataset == "CFD"]
        check(
            set("global_path face_path mask_path face_sha mask_sha".split())
            <= set(d.columns),
            "require verified LUT pairs",
        )
        check(d.race.value_counts().to_dict() == COUNTS, "counts")
        unique(d, "identity")
        unique(d, "ImageKey")
        d = verify(d[d.race == g])
    except Exception as e:
        problems.append(str(e))
    try:
        model, cfg, path = model_for(g, device)
    except Exception as e:
        problems.append(str(e))
    label_error = "missing labels"
    if not problems and a.labels and not a.labels.exists():
        label_error = str(a.labels)
        a.labels = None
    if not problems and a.labels:
        try:
            labels = labels_for(a, d)
        except Exception as e:
            problems.append(str(e))
    source_error = "missing Peggy source"
    if not problems and any(j[0] in DOMAIN for j in jobs):
        try:
            src = source_data(cfg, path)
        except Exception as e:
            source_error = str(e)
    failed = 0
    for j in jobs:
        try:
            if problems:
                raise ValueError(problems)
            if j[0] in SUP and labels is None:
                raise ValueError(label_error)
            if j[0] in DOMAIN and not src:
                raise ValueError(source_error)
            if j[0] == "lab":
                import skimage.color
            if j[0] == "zero" and a.reference:
                check(a.reference.is_file(), a.reference)
            sp = partition(d, a.seed, j[2], j[1])
            if a.run:
                run(
                    a,
                    j,
                    sp,
                    model,
                    path,
                    labels,
                    src if j[0] in DOMAIN else None,
                    device,
                )
            print(*j, "complete" if a.run else "ready")
        except Exception as e:
            failed += 1
            print(*j, "blocked", e)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
