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
