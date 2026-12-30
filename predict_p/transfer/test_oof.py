from .test_methods import *
from .summary import summarize
from predict_p.scripts.run_cfd_transfer import partition, COUNTS
import tempfile, json, pandas as pd
from pathlib import Path


class FullScale(unittest.TestCase):
    def test_oof(self):
        torch.set_num_threads(1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seen = {}
            for seed in [666, 2027, 3407]:
                for g, n in COUNTS.items():
                    torch.manual_seed(seed)
                    model = Tiny()
                    images = (torch.randn(n, 5), torch.randn(n, 5))
                    labels = torch.rand(n, 2)
                    d = pd.DataFrame(
                        dict(
                            raw=[i % 2 for i in range(n)],
                            identity=[f"{g}-{i:03}" for i in range(n)],
                            ImageKey=range(n),
                            Dataset="CFD",
                        )
                    )
                    for fold in range(5):
                        for m in METHODS:
                            torch.manual_seed(seed)
                            shots = "16" if m in SUP else "0"
                            s = partition(d, seed, fold, shots)
                            pool = s.ImageKey[s.role.isin(["train", "adapt"])].tolist()
                            test = s[s.role == "test"].copy()
                            ids = test.ImageKey.tolist()
                            get = lambda ix: tuple(x[ix] for x in images)
                            source = lambda: (
                                get(range(8)),
                                torch.arange(8) / 8,
                                torch.ones(8).bool(),
                            )

                            def predict(y):
                                torch.manual_seed(seed)
                                return fit(
                                    copy.deepcopy(model),
                                    m,
                                    get(pool),
                                    get(ids),
                                    y[pool] if m in SUP else None,
                                    steps=1,
                                    source=source,
                                )[0]

                            p = predict(labels)
                            shuffled = labels.clone()
                            if m in SUP:
                                shuffled[ids] = labels[ids[::-1]]
                            else:
                                shuffled = labels.flip(0)
                            torch.testing.assert_close(p, predict(shuffled))
                            known = seen.setdefault((m, seed), set())
                            self.assertFalse(known.intersection(test.identity))
                            known.update(test.identity)
                            if seed == 666 and m == "zero":
                                f = root / "zero" / f"{g}_{fold}"
                                f.mkdir(parents=True)
                                s.to_csv(f / "splits.csv", index=False)
                                test.assign(
                                    target="Emma_MOS",
                                    Emma_MOS=labels[ids, 0],
                                    Emma_PositiveRate=labels[ids, 1],
                                    seed=seed,
                                    method=m,
                                    shots=shots,
                                    prediction=1 + 5 * p,
                                    raw_output=p,
                                    race=g,
                                    version="lut",
                                ).to_csv(f / "predictions.csv", index=False)
                                from icme30.lut import digest

                                meta = dict(
                                    status="complete",
                                    pairs="syn",
                                    labels="syn",
                                    code="syn",
                                    torch="syn",
                                    python="syn",
                                    device="cpu",
                                    checkpoint=g,
                                    settings=dict(
                                        seed=seed,
                                        fold=fold,
                                        shots=shots,
                                        target="Emma_MOS",
                                        race_ckpt=g,
                                        method=m,
                                        image_version="lut",
                                    ),
                                    artifacts={
                                        file.name: digest(file)
                                        for file in f.glob("*.csv")
                                    },
                                )
                                (f / "manifest.json").write_text(json.dumps(meta))
            self.assertEqual(len(seen), 33)
            self.assertTrue(all(len(v) == 597 for v in seen.values()))
            summarize(root, root / "aggregate")
            self.assertEqual(
                len(pd.read_excel(root / "aggregate/summary.xlsx", sheet_name="oof")), 5
            )

            meta["code"] = "different"
            (f / "manifest.json").write_text(json.dumps(meta))
            self.assertRaises(ValueError, summarize, root, root / "invalid")
