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
            (root / "selection").mkdir()
            for name in ["pair_plan.csv", "split_manifest.csv", "ckpt"]:
                (root / name).write_text("data")
            rows = self.d.assign(checkpoint="ckpt", sha=digest(root / "ckpt")).to_dict(
                "records"
            )
            (root / "selection/selection.json").write_text(
                json.dumps(
                    dict(
                        arch="gated",
                        runs=rows,
                        plan=digest(root / "pair_plan.csv"),
                        split=digest(root / "split_manifest.csv"),
                    )
                )
            )
            self.assertEqual(len(locked(root)), 4)
            (root / "ckpt").write_text("changed")
            self.assertRaises(ValueError, locked, root)


_RACE_CONFIG_LOCAL = ["AS", "AF", "SA", "CA"]
