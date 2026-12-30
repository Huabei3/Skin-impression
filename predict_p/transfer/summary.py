"""Aggregate only comparable complete fold predictions from one suite."""

import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from icme30.metadata import COUNTS, unique


def stats(t):
    y = t[t.target.iloc[0]]
    x = t.prediction
    out = dict(
        n=len(t),
        std=x.std(),
        r=x.corr(y) if x.nunique() > 1 and y.nunique() > 1 else None,
        rho=x.corr(y, "spearman") if x.nunique() > 1 and y.nunique() > 1 else None,
        mae=(x - y).abs().mean(),
        rmse=np.sqrt(((x - y) ** 2).mean()),
    )
    if out["r"] is None:
        out["reason"] = "constant or insufficient"
    if "source02" in t and t.source02.notna().all():
        for k in ["Emma_MOS", "CFD_Attractive_mean"]:
            out["02_" + k] = t.source02.corr(t[k])
    if t.shots.iloc[0] == "0":
        out["positive_rmse"] = np.sqrt(
            ((t.raw_output - t.Emma_PositiveRate) ** 2).mean()
        )
    return out


def compare(t, ref):
    a = unique(t, "identity")
    b = unique(ref, "identity")
    if set(a.index) != set(b.index):
        raise ValueError("different identities")
    b = b.loc[a.index]
    y = a[a.target.iloc[0]].to_numpy()
    if not np.allclose(y, b[b.target.iloc[0]]):
        raise ValueError("label mismatch")
    x = a.prediction.to_numpy()
    z = b.prediction.to_numpy()
    if not all(np.ptp(c) > 0 for c in [x, y, z]):
        return {}
    rng = np.random.default_rng(666)
    ids = rng.integers(len(y), size=(2000, len(y)))

    def corr(v, w):
        v = v - v.mean(1, keepdims=True)
        w = w - w.mean(1, keepdims=True)
        return (v * w).sum(1) / np.sqrt((v * v).sum(1) * (w * w).sum(1))

    lo, hi = np.nanpercentile(corr(x[ids], y[ids]) - corr(z[ids], y[ids]), [2.5, 97.5])
    return dict(delta=np.corrcoef(x, y)[0, 1] - np.corrcoef(z, y)[0, 1], lo=lo, hi=hi)


def summarize(root, out):
    out.mkdir()
    parts = []
    bad = []
    folds = []
    for p in root.glob("*/*/manifest.json"):
        m = json.loads(p.read_text())
        if m["status"] != "complete":
            bad.append([str(p), m.get("reason", m["status"])])
            continue
        t = pd.read_csv(p.parent / "predictions.csv", dtype={"shots": str})
        if t.target.iloc[0] not in t:
            bad.append([str(p), "unlabeled"])
            continue
        if not t.Dataset.eq("CFD").all():
            raise ValueError(p)
        res = stats(t)
        folds.append(dict(path=str(p), **res))
        parts.append(t)
        metric = p.parent / "metrics.json"
        if not metric.exists():
            metric.write_text(pd.Series(res).to_json(double_precision=15))
    rows = []
    if parts:
        d = pd.concat(parts, ignore_index=True)
        for key, t in d.groupby(["target", "method", "shots", "seed"]):
            target, m, s, seed = key
            unique(t, "identity")
            ref = (
                "source"
                if m in ("coral", "mmd", "rsd", "dann")
                else "zero" if s == "0" else "probe"
            )
            for g, u in [*t.groupby("race"), ("all", t)]:
                n = COUNTS.get(g, 597)
                if len(u) != n:
                    bad.append([str((key, g)), f"{len(u)}/{n}"])
                    continue
                b = d[
                    (d.target == target)
                    & (d.method == ref)
                    & (d.shots == s)
                    & (d.seed == seed)
                    & d.race.isin(u.race)
                ]
                rows.append(
                    dict(
                        target=target,
                        method=m,
                        shots=s,
                        seed=seed,
                        race=g,
                        reference=ref,
                        **stats(u),
                        **(compare(u, b) if len(b) == n else {}),
                    )
                )
    with pd.ExcelWriter(out / "summary.xlsx") as w:
        pd.DataFrame(folds).to_excel(w, sheet_name="folds", index=False)
        pd.DataFrame(bad, columns=["run", "reason"]).to_excel(
            w, sheet_name="failures", index=False
        )
        if rows:
            v = pd.DataFrame(rows)
            v.to_excel(w, sheet_name="oof", index=False)
            q = v[v.race != "all"].groupby(["target", "method", "shots", "seed"]).r
            q.mean().where(q.count() == 4).to_excel(w, sheet_name="macro")
            v.groupby(["target", "method", "shots", "race"]).r.agg(
                ["mean", "std"]
            ).to_excel(w, sheet_name="seeds")


if __name__ == "__main__":
    summarize(*map(Path, sys.argv[1:]))
