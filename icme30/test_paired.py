import tempfile, unittest
from .paired import *


class Selection(unittest.TestCase):
    def setUp(self):
        self.d = pd.DataFrame(
            [
                dict(
                    version="v1",
                    race=g,
                    inner="f01",
                    outer="m01",
                    seed=666,
                    steps=2,
                    actual=2,
                    split_hash="s",
                    config="same",
                    initial="same",
                    first=["k"],
                    arch=a,
                    r=0.35,
                )
                for g in _RACE_CONFIG_LOCAL
                for a in ARCH
            ]
        )

    def test_eval_empty_sampler(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from predict_p.data import dataset
        from predict_p.config import Config

        c = Config.get_config_dict()
        c.update(LOCKED_EVAL_ONLY=True, SPLIT_EXPORT_PATH=None)
        with patch.object(dataset, "FacialPreferenceDataset") as ds:
            ds.side_effect = lambda **kw: [1] if kw["split"] == "test" else []
            self.assertEqual(
                [len(x.dataset) for x in dataset.create_data_loaders(c)], [0, 0, 1]
            )

    def test_choice(self):
        self.assertEqual(choose(self.d)[0], "gated")
        self.d.loc[self.d.arch == "se_gated", "r"] += 0.0000001
        self.assertEqual(choose(self.d)[0], "se_gated")
        self.assertEqual(
            choose(self.d.assign(test_label=np.random.rand(len(self.d))))[0], "se_gated"
        )

    def test_bad(self):
        for key, value in [
            ("actual", 1),
            ("seed", 2),
            ("r", np.nan),
            ("initial", "different"),
        ]:
            d = self.d.copy()
            d.loc[0, key] = value
            self.assertRaises(ValueError, choose, d)
        self.assertRaises(ValueError, choose, self.d.iloc[1:])
        self.assertRaises(ValueError, split, "CA", "m02", "m02", [])
        self.assertRaises(
            ValueError, metrics, pd.DataFrame(dict(prediction=[1, 1], y=[0, 1]))
        )

    def test_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertRaises(FileNotFoundError, locked, root)
            plan = self.d.drop(
                columns=["initial", "config", "actual", "first", "r"]
            ).assign(epochs=2)
            plan = pd.concat(
                [plan.assign(seed=i) for i in range(12)], ignore_index=True
            )
            plan["run"] = ["item" + str(i) for i in range(len(plan))]
            plan.to_csv(root / "pair_plan.csv", index=False)
            (root / "split_manifest.csv").write_text("split")
            prov = {"code": io.code_id()}
            io.save_json(root / "provenance.json", prov)
            for r in plan.itertuples(index=False):
                f = root / r.run
                ck = f / f"predict_p_{r.race}_{r.outer}" / "checkpoints/best_model.pth"
                ck.parent.mkdir(parents=True)
                ck.write_bytes(b"data")
                curve = f / "curve.csv"
                curve.write_text("epoch,updates,r\n0,1,0.3\n1,2,0.3\n")
                io.save_json(
                    f / "result.json",
                    dict(
                        plan=signature(r._asdict()),
                        provenance=prov,
                        checkpoint=str(ck.relative_to(root)),
                        sha=digest(ck),
                        curve_sha=digest(curve),
                        actual=2,
                        skipped=0,
                        r=0.3,
                        epoch=0,
                        config="a",
                        initial="a",
                        first=["k"],
                    ),
                )
            select(root, plan)
            self.assertEqual(len(locked(root)), 48)
            path = root / "selection/selection.json"
            lock = json.loads(path.read_text())
            for rows in (lock["runs"][2:], lock["runs"][:-1] + lock["runs"][:1]):
                io.save_json(path, dict(lock, runs=rows))
                self.assertRaises(ValueError, locked, root)
            io.save_json(path, dict(lock, macro=1))
            self.assertRaises(ValueError, locked, root)
            io.save_json(path, lock)
            ck.write_bytes(b"changed")
            self.assertRaises(ValueError, locked, root)


_RACE_CONFIG_LOCAL = ["AS", "AF", "SA", "CA"]
