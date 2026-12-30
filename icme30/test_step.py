import json, tempfile, unittest
from unittest.mock import Mock
from pathlib import Path
import torch
from predict_p.trainer import Trainer
from predict_p.loss import ScoreOnlyLoss
from predict_p.config import Config


class Dummy(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.x = torch.nn.Parameter(torch.linspace(-1, 1, 16).reshape(16, 1))

    def forward(self, *a, **kw):
        return self.x


class TestStep(unittest.TestCase):
    def test_reject(self):
        for fault in ("logits", "loss", "gradient", "constant"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as d:
                t = Trainer.__new__(Trainer)
                t.config = dict(
                    Config.get_config_dict(),
                    OUTPUT_ROOT=d,
                    MODEL_VARIANT="v3",
                    PAIR_NUMERIC_GUARD=True,
                )
                t.model = Dummy()
                t.device = "cpu"
                t._multi_head = True
                t._lab_center = t._lab_vec = False
                t._keep_frozen_backbones_eval = Mock()
                t._get_skin_mask_from_batch = Mock(return_value=None)
                t.scheduler = t.scaler = None
                t.criterion = ScoreOnlyLoss(t.config)
                t.optimizer = Mock()
                x = t.model.x
                if fault == "logits":
                    x.data[0] = torch.nan
                if fault == "gradient":
                    x.register_hook(lambda g: g * torch.nan)
                if fault == "loss":
                    t._compute_loss = Mock(
                        return_value=(torch.tensor(float("inf")), {})
                    )
                keys = list(map(str, range(16)))
                t.train_loader = [
                    dict(
                        original_name=keys,
                        face_rgb=torch.zeros(16, 1),
                        attribute_scores=torch.zeros_like(x),
                        attribute_mask=torch.ones_like(x),
                    )
                ]
                if fault == "constant":
                    t.train_epoch(0)
                    t.optimizer.step.assert_called_once()
                    self.assertTrue(x.grad.isfinite().all())
                else:
                    with self.assertRaises((FloatingPointError, RuntimeError)):
                        t.train_epoch(0)
                    t.optimizer.step.assert_not_called()
                event = json.loads((Path(d) / "numerics.jsonl").read_text().splitlines()[-1])
                self.assertEqual(event["keys"], keys)
                self.assertEqual(event["valid"], [16])
                self.assertEqual(t.first_keys, keys)
