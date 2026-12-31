"""Exploratory architecture comparison. No evaluation before selection."""

import argparse, json, hashlib, random, time, itertools
from pathlib import Path
import numpy as np, pandas as pd
import torch
from . import integrity as io
from .lut import digest, check
from predict_p.train import _RACE_CONFIG

ARCH = ("gated", "se_gated")
KEY = ["version", "race", "outer", "inner", "seed"]


def signature(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=str).encode()
    ).hexdigest()


def version(gt):
    files = sorted(gt.glob("toMax_gt*.xlsx"))
    check(len(files) == 11, "need 11 books")
    return signature({p.name: digest(p) for p in files})


def split(race, outer, inner, keys):
    check(outer != inner, "identity overlap")
    d = pd.DataFrame(dict(image=keys))
    d["race"] = race
    d["outer"] = outer
    d["inner"] = inner
    d["identity"] = d.image.str[:3]
    d["scene"] = d.image.str[:-3]
    d["role"] = np.select(
        [d.identity == outer, d.scene == inner + "rrs02", d.identity == inner],
        ["test", "val", "exclude"],
        default="train",
    )
    d["reason"] = np.where(d.role == "exclude", "inner except rs02", "")
    check(
        not d.image.duplicated().any() and d.groupby("scene").size().eq(33).all(),
        "incomplete scene",
    )
    check(
        d[d.role != "exclude"].groupby("identity").role.nunique().eq(1).all(),
        "identity overlap",
    )
    check(
        (d.role == "val").sum() == 33 and (d.role == "test").sum() == 1155, "holdouts"
    )
    return d


D24 = {
    "CA": ("f01", "f02", "m01"),
    "AS": ("f05", "f06", "m04"),
    "SA": ("f07", "f08", "m07"),
    "AF": ("f09", "f10", "m10"),
}


def plan(gt, seeds, epochs, design="full"):
    if design == "d24":
        check(list(seeds) == [666] and epochs == 300, "D24 requires seed 666 and 300 epochs")
    import openpyxl

    check(epochs > 0 and len(set(seeds)) == len(seeds) > 0, "budget/seeds")
    ver = version(gt)
    items = []
    parts = []
    wb = openpyxl.load_workbook(gt / "toMax_gt.xlsx", read_only=True)
    names = [
        r[0] for ws in wb for r in ws.iter_rows(min_row=2, max_col=1, values_only=True)
    ]
    wb.close()
    check(len(set(names)) == len(names) == 23100, "master keys")
    for race, c in _RACE_CONFIG.items():
        outer = c["test_male"]
        keys = sorted(k for k in names if k[1:3] in c["model_ids"])
        eligible = sorted(set(k[:3] for k in keys) - {outer})
        if design == "d24":
            check(set(D24[race]) <= set(eligible), "D24 identities")
            eligible = D24[race]
        for inner in eligible:
            d = split(race, outer, inner, keys)
            sig = signature(d[["image", "role"]].values.tolist())
            parts.append(d.assign(split_hash=sig))
            per = int((d.role == "train").sum()) // 16
            for seed, arch in itertools.product(seeds, ARCH):
                run = f"{race}_{outer}_{inner}_{seed}_{arch}"
                items.append(
                    dict(
                        version=ver,
                        race=race,
                        outer=outer,
                        inner=inner,
                        seed=seed,
                        arch=arch,
                        run=run,
                        epochs=epochs,
                        steps=per * epochs,
                        split_hash=sig,
                    )
                )
    return pd.DataFrame(items), pd.concat(parts, ignore_index=True)


def config(a, r):
    from predict_p.train import main

    args = f"--model-variant v3 --split-mode loso_strict --fold-model {r.outer} --inner-fold {r.inner} --race {r.race} --multi-head-loss-mask --rgb-backbone simple_cnn --global-backbone simple_cnn --ablation-fusion-type {r.arch} --seed {r.seed} --batch-size 16 --num-workers 4".split()
    args += [
        "--gt-excel",
        str(a.gt / "toMax_gt.xlsx"),
        "--data-root",
        str(a.data),
        "--output-root",
        str(a.out / r.run),
    ]
    c = main(args, config_only=True)
    c["TRAINING"].update(
        num_epochs=r.epochs, early_stopping_patience=r.epochs + 1, mixed_precision=False
    )
    c["DATALOADER"]["persistent_workers"] = False
    c["PAIR_NUMERIC_GUARD"] = True
    c["PAIR_PROVENANCE"] = a.provenance
    c["SPLIT_EXPORT_PATH"] = None
    c["SCENES"] = [
        f"{g}{n}{s}"
        for n in _RACE_CONFIG[r.race]["model_ids"]
        for g in "fm"
        for s in "ir"
        if g + n != r.outer
    ]
    check(
        c["ATTRIBUTE_HEAD_NAMES"][0] == "01Preference"
        and c["NAN_HANDLING"] == "loss_mask"
        and c["ABLATION_FUSION_TYPE"] == r.arch,
        "config",
    )
    return c


def fixed(c):
    return {
        k: v
        for k, v in c.items()
        if k
        not in (
            "ABLATION_FUSION_TYPE",
            "OUTPUT_ROOT",
            "OUTPUT_DIR",
            "CHECKPOINT_DIR",
            "LOG_DIR",
            "RESULT_DIR",
        )
    }


def seed_all(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def evaluate(model, loader, device):
    model.eval()
    scores = []
    ys = []
    with torch.inference_mode():
        for b in loader:
            pred = (
                model(b["face_rgb"].to(device), None, b["global_rgb"].to(device))[:, 0]
                .sigmoid()
                .cpu()
            )
            valid = b["attribute_mask"][:, 0].bool()
            check(valid.all(), "missing Preference label")
            scores.extend(pred.tolist())
            ys.extend(b["attribute_scores"][:, 0].tolist())
    t = pd.DataFrame(
        dict(
            image=[i["original_name"] for i in loader.dataset.data_items],
            prediction=scores,
            y=ys,
        )
    )
    t["identity"] = t.image.str[:3]
    t["scene"] = t.image.str[:-3]
    return t, metrics(t)


def metrics(t):
    check(
        t.prediction.nunique() > 1
        and t.y.nunique() > 1
        and np.isfinite(t[["prediction", "y"]]).all().all(),
        "invalid correlation",
    )
    e = t.prediction - t.y
    return dict(
        r=t.prediction.corr(t.y),
        rho=t.prediction.corr(t.y, "spearman"),
        mae=e.abs().mean(),
        rmse=np.sqrt((e**2).mean()),
        n=len(t),
    )


def train_one(a, r, manifest):
    from predict_p.trainer import Trainer
    from predict_p.models.network import create_model

    c = config(a, r)
    root = a.out / r.run
    state = root / "resume.pth"
    if (
        root.exists()
        and a.resume
        and not state.exists()
        and not (root / "result.json").exists()
    ):
        io.isolate(root)
    if root.exists():
        check(
            a.resume and state.exists() and not (root / "result.json").exists(),
            "existing run",
        )
    seed_all(r.seed)
    tr = Trainer(c)
    tr.train_loader.dataset.pair_keys = True
    check(
        tr.model.attribute_names == c["ATTRIBUTE_HEAD_NAMES"]
        and len(tr.model.attribute_names) == 10,
        "head order",
    )
    check(
        not any(
            c.get(k)
            for k in "ABLATION_LAB_VEC ABLATION_LAB_CENTER ABLATION_FACE_ONLY ABLATION_STAT_STREAM PRIOR_SKIN_MASK_POOL PRIOR_ILLUMINANT_FILM PRIOR_COLOR_RESIDUAL".split()
        )
        and str(c.get("PRIOR_COLOR_ADAPTER", "none")).lower() == "none",
        "forbidden branch",
    )
    check(
        not any(
            getattr(tr.model, k, False)
            for k in (
                "_stat_enabled",
                "_lab_vec_enabled",
                "_lab_center_enabled",
                "_illum_film_enabled",
            )
        ),
        "enabled branch",
    )
    check(
        type(tr.model.fusion).__name__
        == ("SEGatedFusion" if r.arch == "se_gated" else "TwoStreamFusion"),
        "architecture",
    )
    check(
        all(
            any(p is q for g in tr.optimizer.param_groups for q in g["params"])
            for p in tr.model.fusion.parameters()
        ),
        "optimizer",
    )
    # Draw all common parameters from exactly the same gated initialization.
    seed_all(r.seed)
    ref = create_model(dict(c, ABLATION_FUSION_TYPE="gated"), model_variant="v3")
    shared = {
        k: v
        for k, v in ref.state_dict().items()
        if k in tr.model.state_dict() and v.shape == tr.model.state_dict()[k].shape
    }
    tr.model.load_state_dict(shared, strict=False)
    initial = hashlib.sha256(
        b"".join(v.cpu().numpy().tobytes() for v in shared.values())
    ).hexdigest()
    del ref
    check(not len(tr.test_loader.dataset), "test exposed")
    for role, dl in [("train", tr.train_loader), ("val", tr.val_loader)]:
        check(
            all(
                i["face_rgb_path"] != i["global_rgb_path"]
                for i in dl.dataset.data_items
            ),
            "global fallback",
        )
        actual = [i["original_name"] for i in dl.dataset.data_items]
        check(sorted(actual) == sorted(manifest.image[manifest.role == role]), role)
    check(len(tr.train_loader) * r.epochs == r.steps, "budget mismatch")
    history = []
    counter = [0]
    elapsed = 0
    best = -np.inf
    start = time.time()
    fp = signature([r._asdict(), fixed(c)])
    path = Path(c["CHECKPOINT_DIR"]) / "best_model.pth"
    if a.resume and state.exists():
        ck = torch.load(state, map_location="cpu", weights_only=False)
        check(ck["fp"] == fp, "resume config")
        tr.model.load_state_dict(ck["model"])
        tr.optimizer.load_state_dict(ck["opt"])
        tr.scheduler.load_state_dict(ck["sched"])
        history = ck["history"]
        counter[0] = ck["updates"]
        elapsed = ck["elapsed"]
        check(
            ck["initial"] == initial
            and counter[0] == len(history) * len(tr.train_loader),
            "resume budget",
        )
        io.restore(path, ck["best"])
        io.verify_best(path, history, c)
        io.atomic(Path(c["RESULT_DIR"]) / "best_metrics.json", ck["metrics"])
        best = max(v["r"] for v in history)
        tr.best_val_r = best

    def count(*args):
        counter[0] += 1

    tr.optimizer.register_step_post_hook(count)
    first = ck["first"] if history else None
    for epoch in range(len(history), r.epochs):
        seed_all(r.seed + epoch)
        tr.train_loader.sampler.generator = torch.Generator().manual_seed(
            r.seed + epoch
        )
        tr.train_loader.generator = torch.Generator().manual_seed(
            r.seed + epoch + 100000
        )
        tr.train_epoch(epoch)
        if epoch == 0:
            first = tr.first_keys
        check(
            counter[0] == (epoch + 1) * len(tr.train_loader),
            f"update mismatch epoch {epoch+1}",
        )
        check(
            all(torch.isfinite(z).all() for z in tr.model.state_dict().values()),
            "nonfinite state",
        )
        _, v = evaluate(tr.model, tr.val_loader, tr.device)
        history.append(dict(epoch=epoch, updates=counter[0], **v))
        if v["r"] > best:
            best = v["r"]
            tr.best_val_r = best
            tr._save_best(epoch, dict(v, pearson_r=best))
        elapsed_now = elapsed + time.time() - start
        if epoch == 0 or (epoch + 1) % 10 == 0 or epoch + 1 == r.epochs:
            torch.save(
                dict(
                    fp=fp,
                    first=first,
                    initial=initial,
                    best=io.snapshot(path),
                    metrics=(Path(c["RESULT_DIR"]) / "best_metrics.json").read_bytes(),
                    model=tr.model.state_dict(),
                    opt=tr.optimizer.state_dict(),
                    sched=tr.scheduler.state_dict(),
                    history=history,
                    updates=counter[0],
                    elapsed=elapsed_now,
                ),
                root / "resume.tmp",
            )
            (root / "resume.tmp").replace(state)
    io.atomic(root / "curve.csv", pd.DataFrame(history).to_csv(index=False).encode())
    io.verify_best(path, history, c)
    check(counter[0] == r.steps and len(history) == r.epochs, "unfinished")
    updates = counter[0]
    path = Path(c["CHECKPOINT_DIR"]) / "best_model.pth"
    result = dict(
        plan=signature(r._asdict()),
        provenance=a.provenance,
        curve_sha=digest(root / "curve.csv"),
        config=signature(fixed(c)),
        initial=initial,
        first=first,
        actual=updates,
        skipped=r.steps - updates,
        resumed=a.resume,
        seconds=elapsed + time.time() - start,
        checkpoint=str(path.relative_to(a.out)),
        sha=digest(path),
        **max(history, key=lambda v: v["r"]),
    )
    io.save_json(root / "result.json", result)
    check(updates == r.steps, "incomplete updates")
    if tr.writer:
        tr.writer.close()


def choose(d):
    check(
        set(d.race) == set(_RACE_CONFIG)
        and np.isfinite(d.r).all()
        and (d.actual == d.steps).all(),
        "incomplete budget/metrics",
    )
    rows = []
    for key, g in d.groupby(KEY):
        check(len(g) == 2 and set(g.arch) == set(ARCH), "missing pair")
        for k in ["steps", "split_hash", "config", "initial", "first"]:
            check(g[k].map(str).nunique() == 1, k)
        v = g.set_index("arch").r
        rows.append(
            dict(
                zip(KEY, key),
                gated=v.gated,
                se_gated=v.se_gated,
                delta=v.se_gated - v.gated,
            )
        )
    pairs = pd.DataFrame(rows)
    agg = pairs.groupby("race").delta.agg(["mean", "std", "count"])
    agg["wins"] = pairs.delta.gt(0).groupby(pairs.race).sum()
    macro = agg["mean"].mean()
    return ("se_gated" if macro > 0 else "gated"), macro, pairs, agg


def workbook(path, d, pairs, agg, bad, reason, test=None):
    with pd.ExcelWriter(path) as w:
        pd.DataFrame(
            {"architecture": ARCH, "difference": ["TwoStreamFusion", "SEGatedFusion"]}
        ).to_excel(w, sheet_name="config", index=False)
        d.to_excel(w, sheet_name="runs", index=False)
        pairs.to_excel(w, sheet_name="pairs", index=False)
        if not pairs.empty:
            for field in ("seed", "inner"):
                pairs.assign(win=pairs.delta > 0).groupby(["race", field]).agg(
                    delta=("delta", "mean"), wins=("win", "sum"), n=("win", "size")
                ).to_excel(w, sheet_name=field)
        agg.to_excel(w, sheet_name="race")
        pd.DataFrame({"decision": [reason]}).to_excel(
            w, sheet_name="decision", index=False
        )
        pd.DataFrame(bad, columns=["run", "reason"]).to_excel(
            w, sheet_name="failures", index=False
        )
        pd.DataFrame(test).to_excel(w, sheet_name="test", index=False)


def validated(root, r, provenance):
    info = r._asdict()
    folder = root / r.run
    v = json.loads((folder / "result.json").read_text())
    check(not set(v).intersection(info), "result shadows plan")
    check(
        v["plan"] == signature(info) and v["provenance"] == provenance,
        "plan/provenance mismatch",
    )
    expected = folder / f"predict_p_{r.race}_{r.outer}" / "checkpoints/best_model.pth"
    check(
        root / v["checkpoint"] == expected
        and expected.resolve() == expected.absolute()
        and digest(expected) == v["sha"],
        "wrong checkpoint",
    )
    curve = folder / "curve.csv"
    check(digest(curve) == v["curve_sha"], "curve changed")
    h = pd.read_csv(curve, float_precision="round_trip")
    check(
        len(h) == r.epochs
        and list(h.epoch) == list(range(r.epochs))
        and np.isfinite(h.r).all()
        and list(h.updates)
        == [(i + 1) * (r.steps // r.epochs) for i in range(r.epochs)],
        "curve incomplete",
    )
    check(
        v["epoch"] == int(h.r.idxmax())
        and v["r"] == h.r.max()
        and v["actual"] == r.steps
        and v["skipped"] == 0,
        "invalid best or steps",
    )
    return {**info, **v}


def select(root, plan):
    folder = root / "selection"
    check(not (folder / "selection.json").exists(), "already locked")
    folder.mkdir(exist_ok=True)
    provenance = json.loads((root / "provenance.json").read_text())
    check(provenance["code"] == io.code_id(), "code changed")
    rows = []
    bad = []
    for r in plan.itertuples(index=False):
        try:
            rows.append(validated(root, r, provenance))
        except Exception as e:
            bad.append([r.run, str(e)])
    d = pd.DataFrame(rows)
    pairs = pd.DataFrame()
    agg = pd.DataFrame()
    if not bad:
        try:
            arch, macro, pairs, agg = choose(d)
        except ValueError as e:
            bad.append(["pair", str(e)])
    reason = (
        "incomplete" if bad else f"exploratory: macro SE-gated={macro}, winner={arch}"
    )
    pairs.to_csv(folder / "validation_pairs.csv", index=False)
    workbook(folder / "architecture_comparison.xlsx", d, pairs, agg, bad, reason)
    check(not bad, "incomplete; see failures sheet")
    lock = dict(
        rule="equal race mean SE minus gated >0 else gated; exploratory legacy identities",
        arch=arch,
        macro=macro,
        plan=digest(root / "pair_plan.csv"),
        split=digest(root / "split_manifest.csv"),
        runs=rows,
        provenance=provenance,
    )
    io.save_json(folder / "selection.json", lock)


def locked(root):
    lock = json.loads((root / "selection/selection.json").read_text())
    check(
        lock["plan"] == digest(root / "pair_plan.csv")
        and lock["split"] == digest(root / "split_manifest.csv"),
        "plan changed",
    )
    plan = pd.read_csv(root / "pair_plan.csv")
    provenance = json.loads((root / "provenance.json").read_text())
    check(
        provenance == lock["provenance"] and provenance["code"] == io.code_id(),
        "code mismatch",
    )
    ids = [v["run"] for v in lock["runs"]]
    check(
        len(ids) == len(set(ids)) == len(plan) and set(ids) == set(plan.run),
        "missing or duplicate runs",
    )
    by_id = {v["run"]: v for v in lock["runs"]}
    for r in plan.itertuples(index=False):
        check(validated(root, r, provenance) == by_id[r.run], "result changed")
    arch, macro, _, _ = choose(pd.DataFrame([by_id[k] for k in plan.run]))
    check(arch == lock["arch"] and macro == lock["macro"], "decision mismatch")
    runs = [v for v in lock["runs"] if v["arch"] == arch]
    check(len(runs) * 2 == len(plan), "selection count")
    return runs


def external(a, manifest):
    from predict_p.models.network import create_model
    from predict_p.data.dataset import create_data_loaders

    runs = locked(a.out)
    final = a.out / "evaluation"
    check(not final.exists(), "already evaluated")
    dest = a.out / "evaluation.partial"
    if dest.exists() and a.resume:
        io.isolate(dest)
    dest.mkdir()
    rows = []
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for r in runs:
        ck = torch.load(a.out / r["checkpoint"], map_location="cpu", weights_only=False)
        c = ck["config"]
        c["SCENES"] = [r["outer"] + s for s in "ir"]
        model = create_model(c, model_variant="v3").to(device)
        model.load_state_dict(ck["model_state_dict"], strict=True)
        c["LOCKED_EVAL_ONLY"] = True
        train, val, loader = create_data_loaders(c)
        check(
            not len(train.dataset) and not len(val.dataset),
            "unexpected development samples",
        )
        t, v = evaluate(model, loader, device)
        check(
            set(t.image)
            == set(
                manifest.image[
                    (manifest.outer == r["outer"]) & (manifest.role == "test")
                ]
            ),
            "coverage",
        )
        t.to_csv(dest / (r["run"] + ".csv"), index=False)
        rows.append({k: r[k] for k in KEY + ["arch"]} | v)
    d = pd.DataFrame(rows)
    d.to_csv(dest / "test.csv", index=False)
    agg = d.groupby("race")[["r", "rho", "mae", "rmse"]].mean()
    agg.loc["macro"] = agg.mean()
    workbook(
        dest / "architecture_comparison.xlsx",
        pd.DataFrame(runs),
        pd.read_csv(a.out / "selection/validation_pairs.csv"),
        agg,
        [],
        f"exploratory, {d.outer.nunique()} identities",
        d,
    )

    dest.rename(final)


def verify_smoke(a, d):
    # Never lock or evaluate the short timing run.
    rows = []
    for idx, arch in zip((32, 33), ARCH):
        r = list(d.itertuples(index=False))[idx]
        check(
            (r.race, r.outer, r.inner, r.seed, r.arch, r.epochs, r.steps)
            == ("AS", "m05", "f04", 2024, arch, 4, 1152),
            "unexpected smoke plan",
        )
        v = validated(a.out, r, a.provenance)
        c = config(a, r)
        check(signature(fixed(c)) == v["config"], "effective configuration changed")
        curve = pd.read_csv(a.out / r.run / "curve.csv", float_precision="round_trip")
        io.verify_best(a.out / v["checkpoint"], curve.to_dict("records"), c)
        events = [
            json.loads(line)
            for line in (a.out / r.run / "numerics.jsonl").read_text().splitlines()
        ]
        check(
            all(e["event"] == "pearson_skipped" for e in events),
            "numerical failure logged",
        )
        hits = [
            e
            for e in events
            if e["epoch"] == 3
            and e["batch"] == 163
            and any(
                h["head"] == 6 and h["valid"] == 9 and "target" in h["reason"]
                for h in e["heads"]
            )
        ]
        check(hits, "missing AS trigger")
        rows.append((v, hits[-1]["keys"]))
        print(r.run, v["actual"], v["skipped"], v["seconds"], "seconds")
    for field in ("config", "initial", "first", "split_hash"):
        check(rows[0][0][field] == rows[1][0][field], field)
    check(rows[0][1] == rows[1][1], "trigger batch keys")
    print("AS smoke PASS")


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "action", choices=["plan", "check", "run", "select", "test", "verify-smoke"]
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--gt", type=Path, required=True)
    p.add_argument("--data", type=Path, default=Path("/root/autodl-tmp"))
    p.add_argument("--seeds", type=int, nargs="+", default=[666, 2024, 7777])
    p.add_argument("--epochs", type=int, default=1000)
    p.add_argument("--index", type=int)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--design", choices=["full", "d24"], default="full")
    a = p.parse_args()
    if a.design == "d24":
        check(a.action in ("plan", "check", "run", "select"), "screening only")
    root = a.out
    if a.action == "plan":
        d, s = plan(a.gt, a.seeds, a.epochs, a.design)
        provenance = dict(
            code=io.code_id(),
            images=io.images(a.data, s.image.unique()),
            runtime=io.runtime(),
        )
        root.mkdir(parents=True)
        io.save_json(root / "provenance.json", provenance)
        s.to_csv(root / "split_manifest.csv", index=False)
        d.to_csv(root / "pair_plan.csv", index=False)
        workbook(
            root / "architecture_comparison.xlsx",
            d,
            pd.DataFrame(),
            pd.DataFrame(),
            [],
            "Exploratory plan only",
        )
        print(len(d), d.groupby("race").steps.agg(["count", "first"]))
        return
    d = pd.read_csv(root / "pair_plan.csv")
    s = pd.read_csv(root / "split_manifest.csv")
    frozen, keys = plan(a.gt, list(d.seed.unique()), int(d.epochs.iloc[0]), a.design)
    pd.testing.assert_frame_equal(d, frozen)
    pd.testing.assert_frame_equal(s.fillna(""), keys)
    a.provenance = json.loads((root / "provenance.json").read_text())
    check(a.provenance["code"] == io.code_id(), "code changed")
    if a.action != "select":
        check(
            a.provenance["images"] == io.images(a.data, s.image.unique()),
            "image inventory changed",
        )
    if a.action in ("check", "run"):
        check(a.provenance["runtime"] == io.runtime(), "runtime changed")
    if a.action == "verify-smoke":
        return verify_smoke(a, d)
    if a.action == "select":
        with io.exclusive(root, "selection"):
            return select(root, d)
    if a.action == "test":
        with io.exclusive(root, "evaluation"):
            return external(a, s)
    if a.action == "check":
        for k, g in d.groupby(KEY):
            configs = [config(a, r) for r in g.itertuples(index=False)]
            check(fixed(configs[0]) == fixed(configs[1]), k)
        print(json.dumps(configs, default=str, indent=2))
        for sub in ("rendered_face", "rendered_2max"):
            check((a.data / sub).is_dir(), sub)
        return
    check(a.index is not None and 0 <= a.index < len(d), "specify --index")
    r = list(d.itertuples(index=False))[a.index]
    with io.exclusive(root, r.run):
        train_one(a, r, s[(s.outer == r.outer) & (s.inner == r.inner)])


if __name__ == "__main__":
    main()
