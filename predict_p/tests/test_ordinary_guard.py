"""Exercise the ordinary v3 CLI and optimizer with synthetic data only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import torch
from torch.utils.data import Dataset, DataLoader

from predict_p.train import main
from predict_p.trainer import Trainer


class Scores(Dataset):
    def __len__(self):
        return 16

    def __getitem__(self, index):
        score = torch.full((10,), index / 16)
        score[6] = 0
        mask = torch.ones(10)
        mask[6] = float(index < 9)
        mask[2] = float(index < 7)
        row = dict(face_rgb=torch.tensor([index / 16]), attribute_scores=score, attribute_mask=mask)
        if getattr(self, "pair_keys", False):
            row["original_name"] = str(index)
        return row


class Model(torch.nn.Linear):
    is_multi_head = True

    def forward(self, face, *args, **kwargs):
        return super().forward(face)


class OrdinaryGuard(unittest.TestCase):
    def test_cli_update_and_failures(self):
        with tempfile.TemporaryDirectory() as folder:
            config = main(["--model-variant", "v3", "--multi-head-loss-mask",
                           "--race", "CA", "--output-root", folder], config_only=True)
            self.assertTrue(config["PAIR_NUMERIC_GUARD"])
            config.update(DEVICE="cpu", LOGGING={"tensorboard": False})
            model = Model(1, 10)
            model.attribute_names = config["ATTRIBUTE_HEAD_NAMES"]
            loaders = [DataLoader(Scores(), batch_size=16) for _ in range(3)]
            with patch("predict_p.trainer.create_data_loaders", return_value=loaders), \
                    patch("predict_p.trainer.create_model", return_value=model):
                trainer = Trainer(config)
            self.assertIsNone(trainer.scaler)
            initial = model.bias[6].item()
            trainer.train_epoch(0)
            self.assertNotEqual(model.bias[6].item(), initial)
            log = Path(config["RESULT_DIR"]) / "numerics.jsonl"
            events = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual(events[-1]["actual"], 1)
            self.assertEqual(events[0]["heads"], [2])
            self.assertEqual(events[1]["heads"][0]["valid"], 9)
            self.assertEqual(events[1]["keys"][0], "0")
            moment = trainer.optimizer.state[model.bias]["exp_avg"]
            saved = moment.clone()
            moment[0] = float("nan")
            with self.assertRaisesRegex(FloatingPointError, "optimizer"):
                trainer._verify_updates(0, 1)
            moment.copy_(saved)
            with patch.object(trainer.optimizer, "step"), self.assertRaisesRegex(RuntimeError, "update count"):
                trainer.train_epoch(1)
            with torch.no_grad():
                model.bias[0] = float("inf")
            with self.assertRaises(FloatingPointError):
                trainer.validate()
