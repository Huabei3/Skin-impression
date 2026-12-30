"""Offline whitelist and blinded geometry. No target image I/O."""

from pathlib import Path
import pandas as pd
import numpy as np
import re, sys

RACES = {"AS": "AF,AM", "AF": "BF,BM", "SA": "LF,LM", "CA": "WF,WM"}
COUNTS = dict(zip(RACES, [109, 197, 108, 183]))


def race(ds, label):
    k = label.strip().lower().replace("_", "-")
    if ds == "LDS":
        return {
            "east-asian": "AS",
            "black": "AF",
            "west-asian": "SA",
            "white": "CA",
            "east-asian/white": "",
        }[k]
    if ds != "CFD":
        raise ValueError(ds)
    return {n: r for r, v in RACES.items() for n in v.split(",")}[label]


def unique(df, k):
    if df.duplicated(k).any():
        raise ValueError(df[df.duplicated(k)][k])
    return df.set_index(k)


def export(stim, emma, boxes, out):
    out.mkdir()
    st = pd.read_csv(stim, dtype=str)
    eth = unique(
        pd.read_csv(emma / "dataset700/2.LDS/london_faces_info.csv", dtype=str),
        "face_id",
    )
    report = unique(
        pd.read_csv(emma / "cfd/processed/face_report.csv"), ["subject", "file"]
    )
    geo = unique(pd.read_csv(boxes), "key")
    rows = []
    for s in st.itertuples():
        k = s.drawable
        ds = s.group.upper()
        p = Path(s.source)
        if ds == "CFD":
            m = re.fullmatch(r"CFD-([ABLW][FM]-\d{3})-\d{2,3}-N.jpg", p.name)
            assert (
                m
                and s.source == f"1.CFD/{m[1]}/{p.name}"
                and k == p.stem.lower().replace("-", "_")
            )
            identity = m[1]
            tag = identity[:2]
            b = report.loc[(identity, p.name)]
        else:
            identity = p.name[:3]
            assert (
                ds == "LDS"
                and s.source == f"2.LDS/neutral_front/neutral_front/{identity}_03.jpg"
                and k == "lds_" + identity + "_03"
            )
            tag = eth.loc[identity, "face_eth"]
            b = geo.loc[k]
        g = geo.loc[k]
        assert (
            g.rel == s.source
            and g.lut_hash == s.sha256
            and all(b[t] == g[t] for t in "xywh")
        ), k
        r = race(ds, tag)
        rows.append(
            dict(
                Dataset=ds,
                ImageKey=k,
                identity=identity,
                raw=tag,
                normalized=tag.strip().lower().replace("_", "-"),
                race=r,
                status="mapped" if r else "mapping_pending",
                source=s.source,
                sha256=s.sha256,
                how=g.how,
                **{t: b[t] for t in "xywh"},
            )
        )
    df = pd.DataFrame(rows)
    unique(df, "ImageKey")
    unique(df, ["Dataset", "identity"])
    assert len(eth) == 102 and len(df) == 699
    assert df.query("Dataset=='CFD'").race.value_counts().to_dict() == COUNTS
    assert df.query("Dataset=='LDS'").race.value_counts().to_dict() == dict(
        AS=9, AF=13, SA=10, CA=69, **{"": 1}
    )
    print(df.groupby(["Dataset", "race", "how"]).size())
    df.to_csv(out / "whitelist.csv", index=False)
    ratings = []
    for i in range(1, 11):
        files = list((emma / "ExpRes" / str(i)).glob("*Preference*.csv"))
        assert len(files) == 2
        rounds = []
        for f in files:
            t = pd.read_csv(f, header=None, names=["i", "key", "score"])
            v = unique(t[t.key.notna()], "key").score.map(
                dict(zip([-3, -2, -1, 1, 2, 3], range(1, 7)))
            )
            assert set(v.index) == set(df.ImageKey) and v.notna().all(), f
            rounds.append(v)
        ratings.append(sum(rounds) / 2)
    mos = sum(ratings) / 10
    labels = pd.read_excel(
        emma / "analyze/Emma_CFD_Attractive.xlsx",
        "Images",
        usecols="ImageKey Dataset CFD_Model CFD_Group Emma_MOS Emma_PositiveRate CFD_Attractive_mean".split(),
    )
    labels = unique(labels, "ImageKey")
    assert set(labels.index) == set(mos.index)
    np.testing.assert_allclose(
        labels.Emma_MOS, mos.loc[labels.index], atol=1e-10, rtol=0
    )
    labels = labels.loc[df[df.Dataset == "CFD"].ImageKey]
    assert (
        labels.CFD_Model.values == df[df.Dataset == "CFD"].identity.values
    ).all() and (labels.CFD_Model.str[:2] == labels.CFD_Group).all()
    print(labels.Emma_MOS.corr(labels.CFD_Attractive_mean))
    labels.to_csv(out / "labels.csv")
    mos.rename("MOS").rename_axis("ImageKey").to_csv(out / "mos.csv")


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
