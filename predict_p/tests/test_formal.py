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

class LockTests(unittest.TestCase):
    def test_collision_and_resume(self):
        from filelock import Timeout
        from predict_p.formal import run_directory
        with tempfile.TemporaryDirectory() as folder:
            cfg = dict(OUTPUT_DIR=str(Path(folder)/"run"), RANDOM_SEED=666)
            with run_directory(cfg, None) as run:
                with self.assertRaises(Timeout), run_directory(cfg, None):
                    pass
            with self.assertRaises(FileExistsError), run_directory(cfg, None):
                pass
            last = run/"checkpoints/last.pth"
            last.parent.mkdir()
            last.touch()
            with run_directory(cfg, last):
                pass
            with self.assertRaises(ValueError), run_directory(dict(cfg, RANDOM_SEED=42), last):
                pass

    def test_image_content_and_split(self):
        from types import SimpleNamespace
        from predict_p.formal import verify_data
        with tempfile.TemporaryDirectory() as folder:
            cfg = dict(OUTPUT_DIR=folder)
            f = Path(folder)/"a.jpg"
            f.write_bytes(b"abc")
            def loader(key):
                item = dict(original_name=key, face_rgb_path=str(f), global_rgb_path=str(f))
                return SimpleNamespace(dataset=SimpleNamespace(data_items=[item]))
            loaders = [loader(k) for k in "abc"]
            verify_data(cfg, loaders)
            verify_data(cfg, loaders, resume=True)
            with self.assertRaises(ValueError):
                verify_data(cfg, list(reversed(loaders)), resume=True)
            f.write_bytes(b"xyz")
            with self.assertRaises(ValueError):
                verify_data(dict(cfg, LOCKED_EVAL_ONLY=True), loaders)

class BackboneTests(unittest.TestCase):
    def test_mobile_only(self):
        import shlex
        from predict_p.train import main
        script = (Path(__file__).resolve().parents[2]/"run_ablation_traditional.sh").read_text(encoding="utf-8")
        for group, expected in [("mobilenetv3s_v3", True), ("full_v3_loss_mask", False), ("se_fusion_v3", False)]:
            flags = script.split(f'[{group}]="')[1].split('"')[0]
            cfg = main(["--model-variant", "v3", "--multi-head-loss-mask", "--race", "CA",
                        *shlex.split(flags)], config_only=True)
            self.assertEqual(cfg["MODEL"]["face_stream"]["rgb_pretrained"], expected)
            self.assertFalse(cfg["MODEL"]["global_stream"]["pretrained"])

class CacheTests(unittest.TestCase):
    def test_cold_warm_and_new_version(self):
        from PIL import Image
        from predict_p.data.phase1 import Phase1, cache_version
        from predict_p.data.dataset import ResizeKeepAspect
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/"test.png"
            Image.new("RGB", (6, 8), "red").save(p)
            a = Phase1.__new__(Phase1)
            a.sha, a.mode, a.cache_version = "test", "cat16", cache_version()
            args = (p, "f01ih3k_01", ResizeKeepAspect((9, 12)), Path(folder))
            with patch.object(a, "image", side_effect=lambda img, name: img) as convert:
                self.assertEqual(a.cached(*args).tobytes(), a.cached(*args).tobytes())
                self.assertEqual(convert.call_count, 1)
                a.cache_version = "other"
                a.cached(*args)
                self.assertEqual(convert.call_count, 2)

class MaskTests(unittest.TestCase):
    def test_missing_corrupt_empty_valid_and_lost(self):
        from PIL import Image
        import torch
        from predict_p.data.dataset import read_required_mask, check_transformed_mask
        with tempfile.TemporaryDirectory() as d:
            item = {"original_name":"f04ih7k_01"}
            with self.assertRaisesRegex(FileNotFoundError, "f04ih7k_01"):
                read_required_mask(item, d)
            path = Path(d)/"h7k.png"
            item["mask_path"] = str(path)
            path.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "f04ih7k_01"):
                read_required_mask(item, d)
            Image.new("L", (8,8)).save(path)
            with self.assertRaisesRegex(ValueError, "f04ih7k_01"):
                read_required_mask(item, d)
            Image.new("L", (8,8), 255).save(path)
            self.assertEqual(read_required_mask(item,d).mode, "L")
            t = torch.zeros(1,224,224)
            t[0,1,1] = 1
            with self.assertRaisesRegex(ValueError, "f04ih7k_01"):
                check_transformed_mask(t,item)
            t[0,8,8] = 1
            check_transformed_mask(t,item)

class FormalIntegration(unittest.TestCase):
    """Tiny CPU fixtures only. No research data or project training run."""

    def test_interruption_and_inference(self):
        import json
        from types import SimpleNamespace
        import torch
        from torch.utils.data import DataLoader
        from predict_p.formal import run_directory, finish, code_id
        from predict_p.train import main
        from predict_p.trainer import Trainer
        from predict_p.test_only import formal_eval, run_test_with_metadata
        from predict_p.tests.test_ordinary_guard import Scores, Model

        with tempfile.TemporaryDirectory() as d:
            image = Path(d) / "stub"
            image.write_bytes(b"same image")
            def loaders(cfg):
                values = []
                for split in ("train", "val", "test"):
                    dataset = Scores()
                    dataset.data_items = [
                        dict(original_name=f"{split}{j}", face_rgb_path=str(image), global_rgb_path=str(image))
                        for j in range(len(dataset))]
                    values.append(DataLoader(dataset, batch_size=8, shuffle=split == "train"))
                return values

            def build(cfg, **kw):
                model = Model(1, 10)
                model.attribute_names = gt.HEADS
                return model

            def config(tag):
                cfg = main(["--model-variant", "v3", "--multi-head-loss-mask", "--seed", "666",
                            "--race", "AS", "--output-root", d, "--exp-name", tag], config_only=True)
                cfg.update(FORMAL=True, ATTRIBUTE_GT_DIR=d, CODE_SHA=code_id(), DEVICE="cpu", LOGGING={"tensorboard":False})
                cfg["TRAINING"].update(batch_size=8, num_epochs=3)
                return cfg

            def execute(tag, resume=None, interrupt=False):
                torch.manual_seed(765)
                cfg = config(tag)
                with run_directory(cfg, resume) as folder:
                    trainer = Trainer(cfg, resume_path=resume)
                    original = trainer.train_epoch
                    def step(i):
                        if interrupt and i == 1:
                            raise InterruptedError
                        return original(i)
                    trainer.train_epoch = step
                    trainer.train()
                    metrics = trainer.test()
                    finish(cfg, folder, trainer)
                    last = torch.load(folder/"checkpoints/last.pth", weights_only=True)
                    return folder, last, metrics

            with patch("predict_p.trainer.create_data_loaders", loaders), patch("predict_p.trainer.create_model", build), \
                    patch("predict_p.formal.resolve_gt"), patch("predict_p.gt.resolve_gt"):
                with self.assertRaises(InterruptedError):
                    execute("resumed", interrupt=True)
                last = Path(config("resumed")["CHECKPOINT_DIR"])/"last.pth"
                folder, final, metrics = execute("resumed", str(last))
                _, reference, _ = execute("reference")
                for key, tensor in final["model_state_dict"].items():
                    self.assertTrue(torch.equal(tensor, reference["model_state_dict"][key]))
                self.assertEqual(final["best_val_r"], reference["best_val_r"])
                args = SimpleNamespace(resume=str(folder/"checkpoints/best_model.pth"), split="test",
                                       output_root=None, num_workers=0)
                with patch("sys.argv", ["test_only.py", "--formal", "--resume", args.resume]):
                    cfg = formal_eval(args)
                self.assertNotEqual(Path(cfg["OUTPUT_DIR"]), folder)
                trainer = Trainer(cfg)
                res = run_test_with_metadata(trainer, args.resume)
                from predict_p.metrics import evaluate_scores
                comparison = evaluate_scores(res["predictions"][:,0], torch.arange(16).numpy()/16)
                self.assertAlmostEqual(comparison["pearson_r"], metrics["pearson_r"], places=7)
                self.assertEqual(len(json.loads((folder/"data.json").read_text())["splits"]["test"]), 16)

class WorkbookTests(unittest.TestCase):
    def test_center_sheet_names(self):
        import numpy as np
        import openpyxl as xl
        from predict_p.test_only import write_deltae_sheets
        wb = xl.Workbook()
        data = np.array([[55., 11., 22.]])
        record = dict(original_name="f01ih3k_01",scene_person="f01i")
        for name in gt.HEADS:
            write_deltae_sheets(wb, "_"+name, data, data, [record],
                                xl.styles.Font(), xl.styles.PatternFill(), xl.styles.Border())
        self.assertEqual(len(wb.sheetnames),31)
        self.assertTrue(all(len(k) <= 31 for k in wb.sheetnames))
