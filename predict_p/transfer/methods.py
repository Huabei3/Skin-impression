"""Fold-local adaptation. Target test labels never enter this module."""

import torch
from torch import nn
import torch.nn.functional as F

METHODS = "zero probe adabn lpft l2sp ranking multitask coral mmd rsd dann".split()
DOMAIN = METHODS[7:] + ["source"]
SUP = ["probe", "lpft", "l2sp", "ranking", "multitask", "mean", "lab", "head"]


def features(model, images, kind="fused"):
    values = {}

    def capture(_, args, out):
        values.update(face=args[0], global_=args[1], fused=out)

    h = model.fusion.register_forward_hook(capture)
    try:
        logits = model(images[0], None, images[1])
    finally:
        h.remove()
    p = logits[:, model.attribute_names.index("01Preference")].sigmoid()
    return (
        (
            p[:, None]
            if kind == "score"
            else values["global_" if kind == "global" else kind]
        ),
        p,
        logits,
    )


class Reverse(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, weight):
        ctx.weight = weight
        return x.view_as(x)

    @staticmethod
    def backward(ctx, grad):
        return -ctx.weight * grad, None


def distance(method, x, y, log):
    if min(len(x), len(y)) < 2:
        raise ValueError("domain batch below two")
    if method == "coral":

        def cov(z):
            z = z - z.mean(0)
            return z.T @ z / (len(z) - 1)

        return (cov(x) - cov(y)).square().mean() / 4
    if method == "mmd":
        z = torch.cat([x, y])
        d = torch.cdist(z, z, compute_mode="donot_use_mm_for_euclid_dist").square()
        width = d.detach().median().clamp_min(1e-6)
        log["width_sq"] = width.item()
        k = sum(torch.exp(-d / (2 * width * w)) for w in (0.25, 1, 4)) / 3
        n = len(x)
        return k[:n, :n].mean() + k[n:, n:].mean() - 2 * k[:n, n:].mean()
    if method != "rsd":
        raise ValueError(method)
    # QR on independent rows spans the same column space for full batch rank.
    parts = [torch.linalg.svd(z.T.double(), full_matrices=False) for z in (x, y)]
    rank = min(x.size(1) - 1, *[int((s > s.max() * 1e-6).sum()) for _, s, _ in parts])
    log["rank"] = rank
    if rank < 1:
        raise ValueError("zero rank")
    bases = []
    for u, s, v in parts:
        if len(s) > 1 and torch.diff(s).abs().min() < 1e-8 * s.max():
            raise ValueError("degenerate SVD batch")
        bases.append(u[:, :rank])
    c = torch.linalg.svdvals(bases[0].T @ bases[1])
    return ((1 - c.square()).clamp_min(1e-12).sqrt() - 1e-6).sum().float()


def rank_loss(pred, y, groups, gap, log):
    i, j = torch.triu_indices(len(y), len(y), 1, device=y.device)
    log["candidates"] = len(i)
    keep = (y[i] - y[j]).abs() > gap
    if groups is not None:
        keep &= groups[i] == groups[j]
    i, j = i[keep], j[keep]
    log.update(
        pairs=len(i),
        participation=torch.bincount(torch.cat([i, j]), minlength=len(y)).tolist(),
    )
    if not len(i):
        return pred.sum() * 0
    return F.softplus(-(y[i] - y[j]).sign() * (pred[i] - pred[j])).mean()


def ridge(x, y, test, alpha):
    mu = x.mean(0)
    scale = x.std(0, unbiased=False).clamp_min(1e-6)
    z = (x - mu) / scale
    beta = z.T @ torch.linalg.solve(
        z @ z.T + alpha * torch.eye(len(z), device=z.device), y - y.mean()
    )
    return (test - mu) / scale @ beta + y.mean()


def fit(
    model,
    method,
    train,
    test,
    labels=None,
    *,
    source=None,
    steps=20,
    weight=1.0,
    kind="fused",
    scope="both",
    gap=0.0,
    groups=None,
    rank_only=False,
    linear=False,
    alpha=1.0,
    lab=None,
    tail=False
):
    model.eval().requires_grad_(False)
    dev = next(model.parameters()).device
    history = []

    def batch(data, ids):
        return tuple(t[ids].to(dev) for t in data)

    def extract(data, which="fused"):
        with torch.no_grad():
            return torch.cat(
                [
                    features(model, batch(data, slice(i, i + 16)), which)[0]
                    for i in range(0, len(data[0]), 16)
                ]
            )

    n = len(train[0])
    if method == "adabn":
        for name, m in model.named_modules():
            if isinstance(m, nn.modules.batchnorm._BatchNorm) and (
                (
                    scope == "both"
                    and name.startswith(("face_stream.", "global_stream."))
                )
                or name.startswith(scope + "_stream")
            ):
                m.train()
                history.append(
                    dict(
                        layer=name,
                        momentum=m.momentum,
                        before=m.running_mean.clone(),
                        module=m,
                        batches=n // 16 + int(n % 16 > 1),
                        singleton=int(n % 16 == 1),
                    )
                )
        with torch.no_grad():
            for i in range(0, n - 1, 16):
                features(model, batch(train, slice(i, i + 16)))
        for row in history:
            row["drift"] = (
                (row.pop("module").running_mean - row.pop("before")).norm().item()
            )
        model.eval()
    if method in ("zero", "adabn"):
        return extract(test, "score").flatten(), history
    if method in SUP:
        y = labels[:, 0].to(dev)
        if method == "mean":
            return y.mean().expand(len(test[0])), history
        if method in ("probe", "lab") and not linear:
            x, t = (
                lab if method == "lab" else (extract(train, kind), extract(test, kind))
            )
            return ridge(x.to(dev), y, t.to(dev), alpha), [
                dict(dim=x.shape[1], alpha=alpha)
            ]
    if method != "probe":
        kind = "fused"
    feature_kind = "global" if method in DOMAIN and scope == "global" else kind
    dim = features(model, batch(train, slice(0, 2)), feature_kind)[0].shape[1]
    head = nn.Linear(dim, 1).to(dev)
    aux = nn.Linear(dim, 1).to(dev)
    if method in DOMAIN:
        model.fusion.requires_grad_(True)
        model.score_heads["01Preference"].requires_grad_(True)
        if scope == "global":
            model.global_stream.requires_grad_(True)
        discriminator = nn.Sequential(
            nn.Linear(dim, 64), nn.ReLU(), nn.Linear(64, 1)
        ).to(dev)
        params = [p for p in model.parameters() if p.requires_grad]
        opt = torch.optim.AdamW(
            params + (list(discriminator.parameters()) if method == "dann" else []),
            lr=1e-4,
        )
        for step in range(steps):
            images, targets, valid = source()
            x, p, _ = features(
                model, images, "global" if scope == "global" else "fused"
            )
            ok = valid.bool() & targets.isfinite()
            if not ok.any():
                raise ValueError("empty source supervision")
            task = F.mse_loss(p[ok], targets[ok])
            info = dict(
                step=step,
                task=task.item(),
                lr=1e-4,
                trainable=sum(p.numel() for p in params),
                source_std=p.detach().std().item(),
            )
            loss = task
            if method != "source":
                t, q, _ = features(
                    model,
                    batch(
                        train,
                        torch.randperm(
                            n,
                            generator=torch.Generator().manual_seed(
                                torch.initial_seed() + step
                            ),
                        )[:16],
                    ),
                    "global" if scope == "global" else "fused",
                )
                info["target_std"] = q.detach().std().item()
                if method == "dann":
                    lam = weight * (
                        2 / (1 + __import__("math").exp(-10 * (step + 1) / steps)) - 1
                    )
                    z = discriminator(Reverse.apply(torch.cat([x, t]), lam)).flatten()
                    truth = torch.cat(
                        [
                            torch.zeros(len(x), device=dev),
                            torch.ones(len(t), device=dev),
                        ]
                    )
                    penalty = F.binary_cross_entropy_with_logits(z, truth)
                    info.update(
                        acc=((z > 0) == truth.bool()).float().mean().item(), grl=lam
                    )
                else:
                    penalty = weight * distance(method, x, t, info)
                info["domain"] = penalty.item()
                loss = loss + penalty
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
            opt.step()
            history.append(info)
        return extract(test, "score").flatten(), history
    if method not in SUP:
        raise ValueError(method)
    targets = labels.to(dev)
    valid = targets.isfinite()
    if not valid[:, 0].any():
        raise ValueError("no valid labels")
    mean = targets.nanmean(0).nan_to_num()
    scale = (targets - mean).square().nanmean(0).sqrt().nan_to_num().clamp_min(1e-5)
    norm = (targets - mean) / scale
    phases = (
        ["head"]
        if method in ("probe", "head")
        else ["head", "fusion"] + (["tail"] if tail else [])
    )
    snapshot = (
        {k: v.detach().clone() for k, v in model.named_parameters()}
        if method == "l2sp"
        else {}
    )
    for phase in phases:
        if phase == "fusion":
            model.fusion.requires_grad_(True)
        if phase == "tail":
            for stream in (model.face_stream, model.global_stream):
                [m for m in stream.modules() if isinstance(m, nn.Conv2d)][
                    -1
                ].requires_grad_(True)
        shared = {k: v for k, v in model.named_parameters() if v.requires_grad}
        params = list(head.parameters()) + (
            list(aux.parameters()) if method == "multitask" else []
        )
        opt = torch.optim.AdamW(
            [
                dict(params=params, lr=0.001),
                dict(params=list(shared.values()), lr=0.0001),
            ]
        )
        for step in range(steps):
            z = torch.cat(
                [
                    features(model, batch(train, slice(i, i + 16)), kind)[0]
                    for i in range(0, n, 16)
                ]
            )
            pred = head(z).flatten()

            def mse(v, j):
                mask = valid[:, j]
                return F.mse_loss(v[mask], norm[mask, j]) if mask.any() else v.sum() * 0

            loss = mse(pred, 0)
            info = dict(
                phase=phase,
                step=step,
                task=loss.item(),
                lr=0.001,
                shared=list(shared),
                trainable=sum(p.numel() for p in params + list(shared.values())),
            )
            if method == "ranking":
                rank = rank_loss(pred, y, groups, gap, info)
                if rank_only and not info["pairs"]:
                    raise ValueError("no ranking pairs")
                loss = rank if rank_only else loss + weight * rank
            if method == "multitask":
                other = mse(aux(z).flatten(), 1)
                info["aux"] = other.item()
                loss = loss + weight * other
            if method == "l2sp" and shared:
                drift = sum((v - snapshot[k]).square().sum() for k, v in shared.items())
                info["drift"] = drift.item()
                loss = loss + weight * drift
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(
                params + list(shared.values()), 1.0, error_if_nonfinite=True
            )
            opt.step()
            history.append(info)
    return head(extract(test, kind)).detach().flatten() * scale[0] + mean[0], history
