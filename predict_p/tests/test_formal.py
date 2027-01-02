import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from predict_p import gt


class GTTests(unittest.TestCase):
    def test_order(self):
        self.assertEqual([h[:2] for h in gt.HEADS], [f"{i:02d}" for i in range(1,11)])

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "new" / "toMax_gt.xlsx"
            path.parent.mkdir()
            cfg = dict(GT_EXCEL_PATH=str(root / "old" / path.name), MODEL_VARIANT="v3",
                       MULTI_HEAD=True, NAN_HANDLING="loss_mask", ATTRIBUTE_HEAD_NAMES=gt.HEADS)
            for name in gt.APPROVED:
                (path.parent/name).write_text(name)
            hashes = {n:gt.digest(path.parent/n) for n in gt.APPROVED}
            with patch.object(gt, "APPROVED", hashes):
                gt.resolve_gt(cfg, path, formal=True)
                self.assertEqual(Path(cfg["ATTRIBUTE_GT_DIR"]), path.parent)
                with self.assertRaises(ValueError):
                    gt.resolve_gt(cfg, path, root/"old", formal=True)
                child = path.parent / list(hashes)[-1]
                child.write_text("changed")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    gt.resolve_gt(cfg, path, formal=True)
                child.unlink()
                with self.assertRaises(FileNotFoundError):
                    gt.resolve_gt(cfg, path, formal=True)

class ResumeTests(unittest.TestCase):
    def test_nonbest_and_crash_recovery(self):
        import torch
        from predict_p.epoch_state import commit_epoch, restore_formal
        from predict_p.trainer import Trainer
        with tempfile.TemporaryDirectory() as folder:
            t = Trainer.__new__(Trainer)
            t.config = dict(CHECKPOINT_DIR=folder, RESULT_DIR=folder, FORMAL=True)
            t.model = torch.nn.Linear(1, 1)
            t.optimizer = torch.optim.AdamW(t.model.parameters())
            t.scheduler = torch.optim.lr_scheduler.StepLR(t.optimizer, 1)
            t._reset_feminine_head = False
            t.untrained_heads, t.head_coverage = [], {}
            t.best_val_r, t.best_val_loss, t.patience_counter = .83, .01, 0
            last, best = Path(folder)/"last.pth", Path(folder)/"best_model.pth"
            commit_epoch(t, 49, dict(pearson_r=.83, val_loss=.01), True)
            blob = best.read_bytes()
            best.unlink()
            restore_formal(t, torch.load(last, weights_only=True), last)
            self.assertEqual(blob, best.read_bytes())
            t.patience_counter = 2
            commit_epoch(t, 51, dict(pearson_r=.79, val_loss=.03), False)
            t.best_val_r = .79
            ck = torch.load(last, weights_only=True)
            restore_formal(t, ck, last)
            self.assertEqual((t.start_epoch, t.patience_counter, t.best_val_r, t.best_val_loss),
                             (52, 2, .83, .01))
            self.assertFalse(t._is_improved(dict(pearson_r=.8)))
            self.assertEqual(best.read_bytes(), blob)
            best.write_bytes(b"damaged")
            with self.assertRaisesRegex(ValueError, "historical"):
                restore_formal(t, ck, last)

class InferenceTests(unittest.TestCase):
    def test_strict(self):
        import torch
        from predict_p.test_only import load_exact
        with tempfile.TemporaryDirectory() as folder:
            model = torch.nn.Linear(3, 2)
            file = Path(folder)/"best_model.pth"
            def save(**kwargs):
                torch.save(dict(config={}, model_state_dict=kwargs), file)
            with self.assertRaises(FileNotFoundError):
                load_exact(model, {}, file)
            save(**model.state_dict())
            load_exact(model, {}, file)
            save(weight=model.weight)
            with self.assertRaisesRegex(ValueError, "missing"):
                load_exact(model, {}, file)
            save(weight=model.weight, bias=torch.full((2,), float("nan")))
            with self.assertRaisesRegex(ValueError, "Invalid weight"):
                load_exact(model, {}, file)
