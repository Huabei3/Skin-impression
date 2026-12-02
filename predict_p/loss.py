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

    def forward(self, pred_score_logits: torch.Tensor, target_score: torch.Tensor,
                attr_mask: torch.Tensor = None) -> Tuple[torch.Tensor, Dict[str, float]]:
        """
        Args:
            pred_score_logits: (B, 1) or (B, N_attrs) logits.
            target_score: (B, 1) or (B, N_attrs) targets.
            attr_mask: (B, N_attrs) optional mask, 1.0=valid, 0.0=NaN.
                       Only used when pred_score_logits is multi-head (dim > 1).
        """
        target_score = self._maybe_normalize_target_score(target_score)
        target_for_corr = target_score
        target_score = self._apply_label_smoothing(target_score)

        is_multi_head = pred_score_logits.dim() == 2 and pred_score_logits.shape[1] > 1

        if self.ew_enabled:
            with torch.no_grad():
                w = 1.0 + self.ew_lambda * torch.pow(
                    torch.abs(target_score - 0.5) / 0.5, self.ew_gamma
                )
        else:
            w = torch.ones_like(target_score)

        bce_vec = self.bce_logits(pred_score_logits, target_score)

        if is_multi_head and attr_mask is not None and attr_mask.shape == target_score.shape:
            # Multi-head with loss_mask: apply mask to both BCE and SmoothL1
            attr_mask = attr_mask.to(dtype=bce_vec.dtype, device=bce_vec.device)
            # Weighted BCE: per-element BCE * extreme_weight * mask
            bce_masked = (bce_vec * w * attr_mask).sum()
            n_valid = attr_mask.sum().clamp_min(1.0)
            bce = bce_masked / n_valid

            # Masked SmoothL1
            pred_prob = torch.sigmoid(pred_score_logits)
            l1_diff = torch.abs(pred_prob - target_score)
            beta = 1.0
            smooth_l1 = torch.where(
                l1_diff < beta,
                0.5 / beta * l1_diff ** 2,
                l1_diff - 0.5 * beta,
            )
            reg = (smooth_l1 * attr_mask).sum() / n_valid
        else:
            # Original single-head or multi-head without mask
            bce = (bce_vec * w).mean()
            pred_prob = torch.sigmoid(pred_score_logits)
            reg = self.smooth_l1(pred_prob, target_score)

        score_loss = 0.5 * bce + 0.5 * reg

        pearson_loss = pred_score_logits.new_tensor(0.0)
        if self.pearson_weight > 0.0 and pred_prob.numel() > 1:
            if is_multi_head and attr_mask is not None and attr_mask.shape == target_score.shape:
                # Multi-head: per-attribute Pearson with mask, then average
                pearson_sum = pred_score_logits.new_tensor(0.0)
                n_attrs_with_data = 0
                for ia in range(attr_mask.shape[1]):
                    m = attr_mask[:, ia] > 0.5
                    if m.sum() < 2:
                        continue
                    p = pred_prob[:, ia][m]
                    t = target_for_corr[:, ia][m]
                    corr_i = self._pearson_corr(p, t)
                    if torch.isfinite(corr_i):
                        pearson_sum = pearson_sum + (1.0 - corr_i)
                        n_attrs_with_data += 1
                if n_attrs_with_data > 0:
                    pearson_loss = pearson_sum / n_attrs_with_data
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

