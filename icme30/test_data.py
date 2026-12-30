from .lut import *
from .candidate import named, near
import tempfile, unittest
from types import SimpleNamespace


class Inputs(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(race("LDS", "east_asian"), race("LDS", "east-asian"))
        self.assertEqual(race("LDS", "west_asian"), "SA")
        self.assertEqual(race("LDS", "east_asian/white"), "")
        self.assertRaises(KeyError, race, "LDS", "white/black")
        self.assertEqual(race("CFD", "AF"), "AS")

    def test_fit(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.csv"
            head = "fit,scene\n"
            lines = [
                "root/"
                + g
                + "/non_model/01Preference/ellipPara/fitRes.mat,"
                + g
                + "rs01\n"
                for g in ("f01r", "m01r")
            ]
            p.write_text(head + "".join(lines))
            a = named(p)
            p.write_text(head + "".join(reversed(lines)))
            self.assertEqual(a, named(p))
            p.write_text(head + lines[0] * 2)
            self.assertRaises(ValueError, named, p)
            self.assertTrue(near(0, 1e-6))
            self.assertFalse(near(0, 2e-5))

    def test_pair(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            r = SimpleNamespace(
                Dataset="CFD",
                identity="AF-001",
                raw="AF",
                race="AS",
                ImageKey="cfd_af_001_70_n",
                source="1.CFD/AF-001/CFD-AF-001-70-N.jpg",
                x=1,
                y=1,
                w=2,
                h=2,
            )
            f, b, m = paths(r, root)
            f.parent.mkdir(parents=True)
            Image.fromarray(np.arange(75, dtype="uint8").reshape(5, 5, 3)).save(f)
            r.sha256 = digest(f)
            src = root / r.identity / m.name
            src.parent.mkdir()
            Image.new("L", (5, 5), 255).save(src)
            self.assertRaises(FileNotFoundError, pair, r, False, root, root)
            self.assertEqual(pair(r, True, root, root), pair(r, True, root, root))
            r.x = 2
            self.assertRaises(ValueError, pair, r, True, root, root)
            r.race = "AF"
            self.assertRaises(ValueError, paths, r, root)

    def test_metrics(self):
        self.assertEqual(measures([1, 2], [1, 2])["CV"], 0)
        self.assertIsNone(measures([1, 1], [1, 2])["r"])
        self.assertRaises(ValueError, measures, [np.nan, 1], [1, 2])
