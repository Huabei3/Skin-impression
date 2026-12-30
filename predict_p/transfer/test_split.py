import unittest
from predict_p.scripts.run_cfd_transfer import *


class Split(unittest.TestCase):
    def test_split(self):
        for r, n in COUNTS.items():
            d = pd.DataFrame(
                dict(
                    identity=[f"{i:03}" for i in range(n)],
                    ImageKey=range(n),
                    raw=[i % 2 for i in range(n)],
                )
            )
            for seed in [666, 2027, 3407]:
                tests = []
                for f in range(5):
                    a = partition(d, seed, f, "8")
                    b = partition(d.sample(frac=1), seed, f, "16")
                    self.assertTrue(
                        set(a.identity[a.visible]) <= set(b.identity[b.visible])
                    )
                    self.assertEqual(
                        set(a.identity[a.role == "test"]),
                        set(b.identity[b.role == "test"]),
                    )
                    tests.extend(a.identity[a.role == "test"])
                self.assertEqual(sorted(tests), sorted(d.identity))
            self.assertRaises(ValueError, partition, pd.concat([d, d]), 666, 0, "0")

    def test_plan(self):
        a = parser().parse_args(["--suite", "ten", "--plan"])
        self.assertTrue(set(METHODS) <= set(j[0] for j in tasks(a)))
        a.exp_name = "../invalid"
        self.assertRaises(ValueError, list, tasks(a))
