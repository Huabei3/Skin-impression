"""Numerical regression with synthetic logits, optional audit CSV replay. No model."""

import unittest, torch, sys
from predict_p.loss import ScoreOnlyLoss
from predict_p.config import Config


def probe(y, mask, guard=True, constant=False):
    cfg = Config.get_config_dict()
    loss = ScoreOnlyLoss(dict(cfg, PAIR_NUMERIC_GUARD=guard))
    x = torch.linspace(-2, 2, y.numel()).view_as(y)
    if constant:
        x.zero_()
    x.requires_grad_()
    v, _ = loss(x, y, mask)
    grad = torch.autograd.grad(v, x)[0]
    return v.item(), grad, loss.skipped_corr


class Safety(unittest.TestCase):
    def test_guard(self):
        for n in (8, 9, 16):
            y = torch.zeros(16, 1)
            y[n:] = torch.nan
            mask = y.isfinite().float()
            v, g, skips = probe(y, mask)
            self.assertTrue(g.isfinite().all() and g[:n].abs().sum() > 0)
            self.assertEqual(g[n:].abs().sum(), 0)
            self.assertEqual(skips[0]["valid"], n)
            self.assertEqual((~probe(y, mask, False)[1].isfinite()).sum(), n)
            y[:n, 0] = torch.linspace(0, 1, n)
            v, g, skips = probe(y, mask, constant=True)
            self.assertTrue(0 < g.norm() < 10)
            self.assertEqual(skips[0]["reason"], ["prediction"])

    def test_normal(self):
        y = torch.linspace(1, 0, 160).reshape(16, 10)
        y[1::2, 1] = torch.nan
        mask = y.isfinite().float()
        a, g, _ = probe(y, mask, False)
        b, h, skips = probe(y, mask)
        self.assertEqual(a, b)
        self.assertFalse(skips)
        torch.testing.assert_close(g, h, atol=0, rtol=0)
        self.assertEqual(h[1::2, 1].abs().sum(), 0)
        self.assertGreater(h[1::2, 0].abs().sum(), 0)


def replay(gt, csv):
    import openpyxl, pandas as pd
    from pathlib import Path
    from .paired import plan

    torch.set_num_threads(1)
    gt = Path(gt)
    jobs, split = plan(gt, [666, 2024, 7777], 1000)
    scores = []
    for p in [gt / "toMax_gt.xlsx", *sorted(gt.glob("toMax_gt_*.xlsx"))]:
        wb = openpyxl.load_workbook(p, read_only=True)
        rows = {
            k: s
            for w in wb
            for k, s in w.iter_rows(min_row=2, max_col=2, values_only=True)
        }
        wb.close()
        if p.name == "toMax_gt.xlsx":
            order = list(rows)
        else:
            scores.append(rows)
    assert len(scores) == 10
    risk = pd.read_csv(csv)
    assert len(risk) == 143
    for r in risk.itertuples():
        j = jobs.iloc[r.gated_index]
        assert (j.race, j.outer, j.inner, j.seed) == (r.race, r.outer, r.inner, r.seed)
        assert jobs.iloc[r.se_gated_index].split_hash == j.split_hash
        pool = set(
            split.image[(split.split_hash == j.split_hash) & (split.role == "train")]
        )
        names = [k for k in order if k in pool]
        idx = torch.randperm(
            len(names),
            generator=torch.Generator().manual_seed(r.seed + r.epoch_1based - 1),
        )
        keys = [names[i] for i in idx[16 * (r.batch_1based - 1) : 16 * r.batch_1based]]
        y = torch.tensor(
            [[float("nan") if t[k] is None else t[k] for t in scores] for k in keys],
            dtype=torch.float32,
        )
        mask = y.isfinite().float()
        v, g, skip = probe(y, mask)
        assert (
            g.isfinite().all() and g[mask == 0].abs().sum() == 0 and g[:, 6].norm() > 0
        )
        assert any(
            q["head"] == 6 and q["valid"] == r.valid_count and "target" in q["reason"]
            for q in skip
        )
        if r.gated_index == 32 and r.epoch_1based == 3:
            old, bad, _ = probe(y, mask, False)
            print(
                "AS32/33",
                keys,
                "legacy",
                old,
                int((~bad.isfinite()).sum()),
                "guard",
                v,
                g.norm().item(),
                skip,
            )
    print("PASS", len(risk), "risk batches")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        replay(*sys.argv[1:])
    else:
        unittest.main()
