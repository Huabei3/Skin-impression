from __future__ import annotations

from typing import Dict, Tuple

import torch
import torch.nn as nn


class ScoreOnlyLoss(nn.Module):
    """
    Score-only loss for predict_p.

    - BCEWithLogits (with optional extreme weighting)
    - SmoothL1 between sigmoid(logits) and target
    - Optional Pearson penalty to encourage correlation
    """

    def __init__(self, config: Dict):
        super().__init__()
        loss_cfg = config.get("LOSS", {}) or {}

        self.label_smoothing = float(loss_cfg.get("label_smoothing", 0.0))
        self.pearson_weight = float(loss_cfg.get("pearson_weight", 0.0))

        ew_cfg = loss_cfg.get("extreme_weighting", {}) or {}
        self.ew_enabled = bool(ew_cfg.get("enabled", True))
        self.ew_lambda = float(ew_cfg.get("lambda", 2.0))
        self.ew_gamma = float(ew_cfg.get("gamma", 2.0))

        self.bce_logits = nn.BCEWithLogitsLoss(reduction="none")
        self.smooth_l1 = nn.SmoothL1Loss(reduction="mean")

    @staticmethod
    def _maybe_normalize_target_score(target_score: torch.Tensor) -> torch.Tensor:
        if target_score.max() > 1.5:
            return target_score / 10.0
        return target_score

    def _apply_label_smoothing(self, y: torch.Tensor) -> torch.Tensor:
        if self.label_smoothing > 0:
            return y * (1 - self.label_smoothing) + 0.5 * self.label_smoothing
        return y

    @staticmethod
    def _pearson_corr(x: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
        x = x.view(-1)
        y = y.view(-1)
        vx = x - x.mean()
        vy = y - y.mean()
        var_x = (vx * vx).mean()
        var_y = (vy * vy).mean()
        eps = 1e-8
        denom = (var_x * var_y).sqrt().clamp_min(eps)
        cov = (vx * vy).mean()
        corr = cov / denom
        return corr.clamp(-1.0, 1.0)

    def _single_head_loss(self, pred_score_logits: torch.Tensor, target_score: torch.Tensor,
                          attr_mask: torch.Tensor = None):
        """Loss for ONE head. When attr_mask is given, every element of
        BCE / SmoothL1 / Pearson is restricted to the masked (valid) subset."""
        target_score = self._maybe_normalize_target_score(target_score)
        target_for_corr = target_score
        target_score = self._apply_label_smoothing(target_score)

        pred_prob = torch.sigmoid(pred_score_logits)

        if self.ew_enabled:
            with torch.no_grad():
                w = 1.0 + self.ew_lambda * torch.pow(
                    torch.abs(target_score - 0.5) / 0.5, self.ew_gamma
                )
        else:
            w = torch.ones_like(target_score)

        bce_vec = self.bce_logits(pred_score_logits, target_score)

        if attr_mask is not None and attr_mask.shape == target_score.shape:
            m = attr_mask.to(dtype=bce_vec.dtype, device=bce_vec.device)
            n_valid = m.sum().clamp_min(1.0)
            bce = (bce_vec * w * m).sum() / n_valid

            beta = 1.0
            l1_diff = torch.abs(pred_prob - target_score)
            smooth_l1 = torch.where(
                l1_diff < beta,
                0.5 / beta * l1_diff ** 2,
                l1_diff - 0.5 * beta,
            )
            reg = (smooth_l1 * m).sum() / n_valid
        else:
            bce = (bce_vec * w).mean()
            reg = self.smooth_l1(pred_prob, target_score)

        score_loss = 0.5 * bce + 0.5 * reg

        pearson_loss = pred_score_logits.new_tensor(0.0)
        if self.pearson_weight > 0.0 and pred_prob.numel() > 1:
            if attr_mask is not None and attr_mask.shape == target_score.shape:
                keep = attr_mask.view(-1) > 0.5
                p = pred_prob.view(-1)[keep]
                t = target_for_corr.view(-1)[keep]
                if p.numel() >= 2:
                    corr = self._pearson_corr(p, t)
                    if torch.isfinite(corr):
                        pearson_loss = 1.0 - corr
            else:
                corr = self._pearson_corr(pred_prob, target_for_corr)
                if torch.isfinite(corr):
                    pearson_loss = 1.0 - corr

        total = score_loss + self.pearson_weight * pearson_loss
        return total, {
            "total": float(total.item()),
            "score": float(score_loss.item()),
            "pearson": float(pearson_loss.item()),
        }

    def forward(self, pred_score_logits: torch.Tensor, target_score: torch.Tensor,
                attr_mask: torch.Tensor = None) -> Tuple[torch.Tensor, Dict[str, float]]:
        """
        Forward with per-head masked aggregation (audit F01).

        Multi-head + mask:
          - each head's loss is computed ONLY on that head's valid (mask==1) samples,
            i.e. numerator and denominator both restricted to the mask;
          - heads with zero valid samples contribute ZERO loss AND zero gradient;
          - the final loss is the mean over heads that actually have valid samples.
        Missing attributes are filled with 0.0 by the dataset, so any un-masked
        aggregation silently trains those heads toward 0 -> this is the bug F01 fixes.
        """
        num_heads = pred_score_logits.shape[1] if pred_score_logits.dim() == 2 else 1
        if target_score.dim() == 1:
            target_score = target_score.unsqueeze(1)
        if target_score.shape[1] == 1 and num_heads > 1:
            target_score = target_score.expand(-1, num_heads)

        use_mask = (
            num_heads > 1
            and attr_mask is not None
            and attr_mask.shape == target_score.shape
        )

        if not use_mask:
            return self._single_head_loss(pred_score_logits, target_score)

        mask = attr_mask.to(dtype=target_score.dtype, device=target_score.device)
        total = pred_score_logits.new_tensor(0.0)
        score_sum = 0.0
        pearson_sum = 0.0
        valid_heads = 0
        for i in range(num_heads):
            head_mask = mask[:, i]
            n_valid = float(head_mask.sum().item())
            if n_valid < 1.0:
                continue  # head entirely missing -> contributes exactly zero
            head_loss, head_info = self._single_head_loss(
                pred_score_logits[:, i:i + 1],
                target_score[:, i:i + 1],
                attr_mask=head_mask.unsqueeze(1),
            )
            total = total + head_loss
            score_sum += head_info["score"]
            pearson_sum += head_info["pearson"]
            valid_heads += 1

        if valid_heads == 0:
            zero = pred_score_logits.sum() * 0.0  # keeps the graph, zero gradient
            return zero, {"total": 0.0, "score": 0.0, "pearson": 0.0}

        total = total / float(valid_heads)
        return total, {
            "total": float(total.item()),
            "score": score_sum / float(valid_heads),
            "pearson": pearson_sum / float(valid_heads),
        }

