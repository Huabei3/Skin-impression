from __future__ import annotations

from typing import Dict, Optional, Tuple

import torch
import torch.nn as nn


class ScoreOnlyLoss(nn.Module):
    """
    Score-only loss for predict_p.

    - BCEWithLogits (with optional extreme weighting)
    - SmoothL1 between sigmoid(logits) and target
    - Optional Pearson penalty to encourage correlation

    Supports multi-head: when pred_score_logits is (B, N) and target_score is (B, N),
    computes loss per head and returns mean.
    """

    def __init__(self, config: Dict):
        super().__init__()
        self.guarded = bool(config.get("PAIR_NUMERIC_GUARD", False))
        loss_cfg = config.get("LOSS", {}) or {}

        self.label_smoothing = float(loss_cfg.get("label_smoothing", 0.0))
        self.pearson_weight = float(loss_cfg.get("pearson_weight", 0.0))
        # F24: Pearson 项至少需要这么多个有效样本才参与，避免小 batch/低覆盖 head 的 r 爆炸
        self.pearson_min_samples = int(loss_cfg.get("pearson_min_samples", 8))
        # F11: "auto" = 旧启发式；给数字则按该标度固定换算（例：GT 为 0–10 时设 10）
        self.label_scale = loss_cfg.get("label_scale", "auto")

        ew_cfg = loss_cfg.get("extreme_weighting", {}) or {}
        self.ew_enabled = bool(ew_cfg.get("enabled", True))
        self.ew_lambda = float(ew_cfg.get("lambda", 2.0))
        self.ew_gamma = float(ew_cfg.get("gamma", 2.0))

        # F08: 多 head 但 target 只有 1 列 ⇒ 默认报错，不再静默 expand
        self.allow_shared_target = bool(config.get("ALLOW_SHARED_TARGET", False))

        self.bce_logits = nn.BCEWithLogitsLoss(reduction="none")
        self.smooth_l1 = nn.SmoothL1Loss(reduction="mean")
        # F01: 逐元素版本，供 masked 分支做 (loss * mask).sum() / mask.sum()
        self.smooth_l1_none = nn.SmoothL1Loss(reduction="none")

    def _maybe_normalize_target_score(self, target_score: torch.Tensor) -> torch.Tensor:
        """F11: 标度由 config 显式声明；只有 "auto" 才沿用"本 batch 本列 max>1.5 就 ÷10"的旧启发式。

        旧启发式的问题：同一列在不同 batch 上可能得出不同结论（取决于该 batch 恰好有没有极值），
        导致同一 epoch 内混用两种标度。
        """
        if self.label_scale != "auto":
            scale = float(self.label_scale)
            return target_score if scale == 1.0 else target_score / scale
        if target_score.max() > 1.5:
            return target_score / 10.0
        return target_score

    def _apply_label_smoothing(self, y: torch.Tensor) -> torch.Tensor:
        if self.label_smoothing > 0:
            return y * (1 - self.label_smoothing) + 0.5 * self.label_smoothing
        return y

    @staticmethod
    def _pearson_corr(x: torch.Tensor, y: torch.Tensor, guarded=False) -> torch.Tensor:
        x = x.view(-1)
        y = y.view(-1)
        vx = x - x.mean()
        vy = y - y.mean()
        var_x = (vx * vx).mean()
        var_y = (vy * vy).mean()
        eps = 1e-8
        product = var_x * var_y
        denom = product.clamp_min(eps ** 2).sqrt() if guarded else product.sqrt().clamp_min(eps)
        cov = (vx * vy).mean()
        corr = cov / denom
        return corr.clamp(-1.0, 1.0)

    def _single_head_loss(
        self,
        pred_score_logits: torch.Tensor,
        target_score: torch.Tensor,
        mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, float, float]:
        """计算单个 head 的 loss。返回 (total, score_loss_val, pearson_loss_val)。

        F01: mask 非空时按「有效样本归一」计算——
        `(per_element_loss * mask).sum() / mask.sum()`，
        被掩掉的样本对 loss 与梯度均为 0 贡献（旧实现是 `mean_all * (valid/B)`，
        假 0 目标仍进梯度）。

        F40（2026-12-12）：F36 把缺失 target 从 0.0 改成 NaN 之后，这里必须先
        `nan_to_num` 再算 BCE。否则 `bce_vec` 里含 NaN，而 **NaN × 0 = NaN**，
        `(bce_vec * w * m).sum()` 整个变 NaN —— 每个 batch 都 NaN，训练立刻全废。
        语义不变：被 mask 掉的位置乘 0 后仍为 0，只是不再让 NaN 泄漏到求和里。
        """
        target_score = self._maybe_normalize_target_score(target_score)
        target_for_corr = target_score
        target_score = self._apply_label_smoothing(target_score)
        # F40: 切断 NaN 源（缺失位在 mask 里是 0，数值本身取 0 即可，不会影响梯度）。
        # 只在确实存在非有限值时才调用，否则会引入多余的浮点误差，
        # 让"无掩码单头"路径与旧实现不再逐位一致（check_F01 的 [D] 会因此失败）。
        if not torch.isfinite(target_score).all():
            target_score = torch.nan_to_num(target_score, nan=0.0, posinf=0.0, neginf=0.0)
            target_for_corr = torch.nan_to_num(target_for_corr, nan=0.0, posinf=0.0, neginf=0.0)

        if self.ew_enabled:
            with torch.no_grad():
                w = 1.0 + self.ew_lambda * torch.pow(torch.abs(target_score - 0.5) / 0.5, self.ew_gamma)
        else:
            w = torch.ones_like(target_score)

        bce_vec = self.bce_logits(pred_score_logits, target_score)
        pred_prob = torch.sigmoid(pred_score_logits)

        if mask is not None:
            m = mask.to(dtype=bce_vec.dtype, device=bce_vec.device).view(-1, 1)
            m = m.expand_as(bce_vec)
            denom = m.sum().clamp_min(1.0)
            bce = (bce_vec * w * m).sum() / denom
            reg = (self.smooth_l1_none(pred_prob, target_score) * m).sum() / denom
        else:
            bce = (bce_vec * w).mean()
            reg = self.smooth_l1(pred_prob, target_score)

        score_loss = 0.5 * bce + 0.5 * reg

        # F24: 保持 tensor（旧实现 float(...item()) 使这一项对梯度贡献恒为 0）
        pearson_loss = pred_prob.new_tensor(0.0)
        if self.pearson_weight > 0.0 and pred_prob.numel() > 1:
            p_sel, t_sel = pred_prob, target_for_corr
            if mask is not None:
                sel = mask.to(device=pred_prob.device).view(-1, 1).expand_as(pred_prob) > 0.5
                p_sel = None if int(sel.sum()) < self.pearson_min_samples else pred_prob[sel]
                t_sel = target_for_corr[sel]
            elif pred_prob.numel() < self.pearson_min_samples:
                p_sel = None
            if self.guarded and p_sel is not None:
                # Range testing also catches identical values with rounded means.
                flat = [name for name, z in (("prediction", p_sel), ("target", t_sel))
                        if z.min() == z.max()]
                if flat:
                    self.skipped_corr.append(dict(head=self.head_index, reason=flat, valid=p_sel.numel()))
                    p_sel = None
            if p_sel is not None:
                corr = self._pearson_corr(p_sel, t_sel, self.guarded)
                if torch.isfinite(corr):
                    pearson_loss = 1.0 - corr

        total = score_loss + self.pearson_weight * pearson_loss
        return total, float(score_loss.item()), float(pearson_loss.detach().item())

    def forward(
        self,
        pred_score_logits: torch.Tensor,
        target_score: torch.Tensor,
        mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, Dict[str, float]]:
        """
        Args:
            pred_score_logits: (B, 1) or (B, N) for multi-head
            target_score: (B, 1) or (B, N), matching pred shape
            mask: (B, N) optional valid_mask, 1=valid, 0=NaN.
                  Used in loss_mask mode to ignore NaN positions.
        Returns:
            total_loss, loss_dict
        """
        # F29: 只看 mask 是否存在，不再用 mask.any() 做 batch 级判断。
        # 旧写法 `mask is not None and mask.any()` 在"整批全缺失"时会静默退回无掩码路径，
        # 让 target 里的 0.0 占位当成真标签进梯度。论文要求的是逐头判断，
        # 某头整批缺失就跳过该头（见下面的 continue），而不是整批降级。
        self.skipped_corr = []
        self.head_index = 0
        use_mask = mask is not None
        if self.guarded:
            valid = torch.isfinite(target_score)
            if use_mask:
                if not torch.all((mask == 0) | (mask == 1)):
                    raise FloatingPointError("Invalid score mask")
                valid = valid | (mask == 0)
            if not valid.all():
                raise FloatingPointError("Nonfinite score with valid label")
        # --- 多头：逐 head 计算取平均 ---
        if pred_score_logits.dim() == 2 and pred_score_logits.shape[1] > 1:
            num_heads = pred_score_logits.shape[1]
            # target 形状兼容：(B,) → (B,1)；或 (B,N) 直接匹配
            if target_score.dim() == 1:
                target_score = target_score.unsqueeze(1)
            if target_score.shape[1] == 1 and num_heads > 1:
                # F08: 这是"多属性 GT 没加载进来"的典型信号，默认报错而不是静默 expand
                if not self.allow_shared_target:
                    raise RuntimeError(
                        f"pred 有 {num_heads} 个 head，但 target 只有 1 列 —— 多属性 GT 没有生效，"
                        "10 个 head 会学同一个标签。请检查 --attribute-gt-dir / toMax_gt_*.xlsx；"
                        "确实要共享标签时加 config ALLOW_SHARED_TARGET=True。"
                    )
                target_score = target_score.expand(-1, num_heads)

            total = pred_score_logits.new_tensor(0.0)
            score_sum = 0.0
            pearson_sum = 0.0
            valid_heads = 0
            for i in range(num_heads):
                self.head_index = i
                head_mask = mask[:, i] if use_mask else None     # (B,)
                if head_mask is not None and float(head_mask.sum()) == 0.0:
                    continue                     # 该 head 全缺失，跳过（避免 0/0）
                head_loss, s_val, p_val = self._single_head_loss(
                    pred_score_logits[:, i:i+1],
                    target_score[:, i:i+1],
                    head_mask,                        # F01: 掩码在 loss 内部生效
                )
                total = total + head_loss
                score_sum += s_val
                pearson_sum += p_val
                valid_heads += 1
            if valid_heads == 0:
                # F29: 整批所有 head 都缺失时，必须返回一个"挂在计算图上但梯度为 0"的
                # 标量，否则 backward() 会因 loss 无 grad_fn 而报错。
                zero = pred_score_logits.sum() * 0.0
                return zero, {"total": 0.0, "score": 0.0, "pearson": 0.0}
            total = total / float(valid_heads)
            return total, {
                "total": float(total.detach().item()),
                "score": score_sum / float(valid_heads),
                "pearson": pearson_sum / float(valid_heads),
            }

        # --- 单头（原始逻辑；若给了形状匹配的 mask 则同样按有效样本归一） ---
        single_mask = mask if (use_mask and tuple(mask.shape) == tuple(target_score.shape)) else None
        total, s_val, p_val = self._single_head_loss(pred_score_logits, target_score, single_mask)
        return total, {
            "total": float(total.item()),
            "score": s_val,
            "pearson": p_val,
        }

