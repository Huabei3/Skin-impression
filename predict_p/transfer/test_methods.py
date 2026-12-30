import unittest, copy, torch
from .methods import *


class Fusion(nn.Module):
    def __init__(self):
        super().__init__()
        self.layer = nn.Linear(12, 12)

    def forward(self, x, y):
        return self.layer(torch.cat([x, y], 1))


class Tiny(nn.Module):
    def __init__(self):
        super().__init__()
        self.face_stream = nn.Sequential(nn.Linear(5, 6), nn.BatchNorm1d(6))
        self.global_stream = copy.deepcopy(self.face_stream)
        self.fusion = Fusion()
        self.attribute_names = ["other", "01Preference"]
        self.score_heads = nn.ModuleDict(
            {k: nn.Linear(12, 1) for k in self.attribute_names}
        )

    def forward(self, x, uv, y):
        z = self.fusion(self.face_stream(x), self.global_stream(y))
        return torch.cat([h(z) for h in self.score_heads.values()], 1)


class Algorithms(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(11)
        self.model = Tiny()
        self.data = (torch.randn(8, 5), torch.randn(8, 5))
        self.labels = torch.rand(8, 2)

    def run_one(self, m, **kwargs):
        torch.manual_seed(66)
        model = copy.deepcopy(self.model)
        y = self.labels[:, 0].clone()
        y[0] = torch.nan
        p, h = fit(
            model,
            m,
            self.data,
            self.data,
            self.labels if m in SUP else None,
            steps=2,
            source=lambda: (self.data, y, y.isfinite()),
            **kwargs
        )
        self.assertTrue(torch.isfinite(p).all())
        for k, v in model.state_dict().items():
            if "running_" in k:
                self.assertEqual(
                    torch.equal(v, self.model.state_dict()[k]), m != "adabn"
                )
        changed = not torch.equal(
            model.fusion.layer.weight, self.model.fusion.layer.weight
        )
        self.assertEqual(
            changed, m in DOMAIN + ["lpft", "l2sp", "ranking", "multitask"]
        )
        return p

    def test_all(self):
        for m in METHODS + ["source", "head", "mean"]:
            with self.subTest(method=m):
                self.run_one(m)
        self.run_one("probe", linear=True)
        torch.testing.assert_close(self.run_one("lpft"), self.run_one("l2sp", weight=0))

    def test_dist(self):
        for m in ["coral", "mmd", "rsd"]:
            x = torch.randn(5, 12, requires_grad=True)
            self.assertAlmostEqual(distance(m, x, x, {}).item(), 0, places=5)
            d = distance(m, x, torch.randn(4, 12), {})
            d.backward()
            self.assertGreater(x.grad.norm().item(), 0)
        x = torch.randn(4, requires_grad=True)
        Reverse.apply(x, 0.4).sum().backward()
        torch.testing.assert_close(x.grad, torch.full_like(x, -0.4))
        self.assertEqual(rank_loss(x, torch.ones(4), None, 0, {}).item(), 0)

    def test_unlabeled(self):
        for m in ["zero", "adabn", *DOMAIN]:
            a = self.run_one(m)
            self.labels[:, 1].uniform_()
            torch.testing.assert_close(a, self.run_one(m))
