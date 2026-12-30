"""Interrupt a scripted loop. No model training, optimizer update or test calls."""

from .paired import *
from unittest.mock import patch
from types import SimpleNamespace as NS
import unittest, tempfile


class TwoStreamFusion(torch.nn.Linear):
    pass


class Script(torch.nn.Module):
    def __init__(self, c, **kw):
        super().__init__()
        self.fusion = TwoStreamFusion(1, 1)
        self.attribute_names = c["ATTRIBUTE_HEAD_NAMES"]


class Recovery(unittest.TestCase):
    def test_restart(self):
        from predict_p import trainer

        def loaders(c):
            def make(names):
                d = NS(
                    data_items=[
                        dict(original_name=k, face_rgb_path="f", global_rgb_path="g")
                        for k in names
                    ]
                )

                class Loader:
                    dataset = d
                    sampler = NS()

                    def __len__(self):
                        return 1

                return Loader()

            return make(["a"]), make(["b"]), NS(dataset=[])

        class Stop(Exception):
            pass

        class Sim:
            def __init__(self, c):
                for k in ["CHECKPOINT_DIR", "RESULT_DIR"]:
                    Path(c[k]).mkdir(parents=True, exist_ok=True)
                self.config = c
                self.model = Script(c)
                self.optimizer = NS(
                    param_groups=[dict(params=list(self.model.parameters()))],
                    register_step_post_hook=lambda cb: setattr(self, "hook", cb),
                    state_dict=lambda: {},
                    load_state_dict=lambda x: None,
                )
                self.scheduler = self.optimizer
                self.train_loader, self.val_loader, self.test_loader = loaders(c)
                self.writer = None
                self.device = "cpu"

            def train_epoch(self, e):
                self.first_keys = ["a"]
                if e == 2 and interrupt:
                    raise Stop
                self.hook()
                self.model.epoch = e

            def _save_best(self, e, v):
                torch.save(
                    dict(
                        epoch=e,
                        metrics=v,
                        best_val_r=v["r"],
                        config=self.config,
                        model_state_dict=self.model.state_dict(),
                    ),
                    Path(self.config["CHECKPOINT_DIR"]) / "best_model.pth",
                )
                (Path(self.config["RESULT_DIR"]) / "best_metrics.json").write_text("{}")

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            trainer, "Trainer", Sim
        ), patch("predict_p.models.network.create_model", Script), patch(
            "icme30.paired.evaluate",
            lambda model, *a: (
                None,
                dict(
                    r=([0.5, 0.9, 0.4] if interrupt else [0.5, 0.3, 0.4])[model.epoch]
                ),
            ),
        ):
            a = NS(out=Path(tmp), resume=False, provenance={"code": "test"})
            r = next(
                pd.DataFrame(
                    [dict(run="x", arch="gated", seed=1, epochs=3, steps=3)]
                ).itertuples(index=False)
            )
            manifest = pd.DataFrame(dict(image=["a", "b"], role=["train", "val"]))

            def cfg(a, r):
                return dict(
                    ATTRIBUTE_HEAD_NAMES=list(range(10)),
                    CHECKPOINT_DIR=str(a.out / "x/ck"),
                    RESULT_DIR=str(a.out / "x/res"),
                )

            with patch("icme30.paired.config", cfg):
                interrupt = True
                self.assertRaises(Stop, train_one, a, r, manifest)
                a.resume = True
                interrupt = False
                train_one(a, r, manifest)
                res = json.loads((a.out / "x/result.json").read_text())
                self.assertEqual((res["r"], res["epoch"], res["actual"]), (0.5, 0, 3))
                a.out = a.out / "uninterrupted"
                a.resume = False
                train_one(a, r, manifest)
                other = json.loads((a.out / "x/result.json").read_text())
                for k in ("r", "epoch", "actual", "initial", "first", "curve_sha"):
                    self.assertEqual(res[k], other[k])
