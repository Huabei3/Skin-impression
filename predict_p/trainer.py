from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.cuda.amp import GradScaler, autocast
from torch.utils.tensorboard import SummaryWriter
from tqdm import tqdm

from .data.dataset import create_data_loaders

from .loss import ScoreOnlyLoss
from .metrics import evaluate_scores
from .models import create_model

logger = logging.getLogger(__name__)


class Trainer:
    _updates = None

    def __init__(self, config: Dict, resume_path: Optional[str] = None, reset_feminine_head: bool = False):
        self.config = config
        self.device = torch.device(config.get("DEVICE", "cuda") if torch.cuda.is_available() else "cpu")
        self.resume_path = resume_path
        self._reset_feminine_head = reset_feminine_head

        self._setup_directories()

        logger.info("Loading datasets...")
        self.train_loader, self.val_loader, self.test_loader = create_data_loaders(self.config)
        if config.get("FORMAL"):
            from .formal import verify_data
            verify_data(config, [self.train_loader, self.val_loader, self.test_loader], resume=bool(resume_path))
        if config.get("PAIR_NUMERIC_GUARD"):
            for loader in (self.train_loader, self.val_loader, self.test_loader):
                if loader is not None:
                    loader.dataset.pair_keys = True
        logger.info(f"Train samples: {len(self.train_loader.dataset)}")
        logger.info(f"Val samples: {len(self.val_loader.dataset)}")
        logger.info(f"Test samples: {len(self.test_loader.dataset)}")

        model_variant = str(self.config.get("MODEL_VARIANT", "v1")).lower().strip()
        logger.info(f"Initializing model (predict_p:{model_variant}, no stat stream)...")
        self.model = create_model(self.config, model_type="full", use_attention=True, model_variant=model_variant).to(self.device)
        self.criterion = ScoreOnlyLoss(self.config)

        # 多 head 标记
        self._multi_head = bool(self.config.get("MULTI_HEAD", False)) and self.model.is_multi_head
        self._attribute_names = list(self.model.attribute_names) if self._multi_head else []
        # F30: 从 dataset 取「本 split 内每个 head 的有效样本数」，用于标记死 head
        self.head_coverage = dict(getattr(self.train_loader.dataset, "head_coverage", {}) or {})
        self.untrained_heads = list(getattr(self.train_loader.dataset, "untrained_heads", []) or [])
        if self.untrained_heads:
            logger.warning(
                "[dead-head] 本 race 的 train split 里这些 head 无有效标签，不会被训练："
                f"{self.untrained_heads}（test 指标应记为 N/A）"
            )
        # Statistical Stream
        self._stat_enabled = bool(self.config.get("ABLATION_STAT_STREAM", False))
        # A9: Lab center regression
        self._lab_center = bool(self.config.get("ABLATION_LAB_CENTER", False)) and self._multi_head
        if self._lab_center:
            self.center_l1 = nn.L1Loss(reduction="none")

        # ===== A13/A14/A15: lab_values 输入 + delta Lab 目标 =====
        self._lab_vec = bool(self.config.get("ABLATION_LAB_VEC", False))
        _ch = str(self.config.get("LAB_DELTA_CHANNELS", "none")).strip().lower()
        _dm = {"none": (0.0, 0.0, 0.0),   # A15: 直接回归 lab_center
               "l":    (1.0, 0.0, 0.0),   # A14: 只 L 学 delta
               "ab":   (0.0, 1.0, 1.0),
               "lab":  (1.0, 1.0, 1.0),   # A13: L*a*b* 全学 delta
               "all":  (1.0, 1.0, 1.0)}
        if _ch not in _dm:
            raise ValueError(f"Unknown LAB_DELTA_CHANNELS={_ch!r} (none/L/ab/Lab)")
        self._delta_channels = _ch
        self._delta_mask = torch.tensor(_dm[_ch])                   # (3,) 1=delta, 0=raw
        self._delta_lab = bool(self._lab_center) and bool(self._delta_mask.sum() > 0)
        _sc = str(self.config.get("LAB_DELTA_SCALE", "2,8,10")).split(",")
        self._delta_scale = torch.tensor([float(x) for x in _sc] + [8.0] * (3 - len(_sc)))[:3]
        # =====================================================

        self._setup_optimizer()
        self._setup_scheduler()

        self.scaler = GradScaler() if self.config["TRAINING"].get("mixed_precision", True) else None
        self.writer: Optional[SummaryWriter] = None
        if bool(self.config.get("LOGGING", {}).get("tensorboard", True)):
            self.writer = SummaryWriter(log_dir=str(self.config["LOG_DIR"]))

        self.best_val_loss = float("inf")
        # F02: 择优判据改为 val_Pearson_r（01Preference head）；val_loss 仅作记录
        self.best_val_r = -float("inf")
        self.patience_counter = 0
        self.start_epoch = 0
        # F31: 统计被跳过的非有限 loss batch 数（跳过发生在 backward 之前）
        self.nonfinite_batches = 0

        # --- resume ---
        if self.resume_path is not None:
            self._resume_from_checkpoint(self.resume_path)

        if config.get("PAIR_NUMERIC_GUARD") and "PAIR_PROVENANCE" not in config:
            self._updates = 0
            self.optimizer.register_step_post_hook(self._count_update)

    def _count_update(self, optimizer, args, kwargs):
        self._updates += 1

    def _numeric_event(self, kind, **info):
        # Paired runs have a private output root. Ordinary runs share it across races.
        root = Path(self.config["RESULT_DIR"] if self._updates is not None
                    else self.config["OUTPUT_ROOT"])
        run = root.parent.name if self._updates is not None else root.name
        with (root / "numerics.jsonl").open("a", encoding="utf8") as stream:
            stream.write(json.dumps(dict(run=run, event=kind, **info)) + "\n")

    def _verify_updates(self, epoch, batches):
        planned = len(self.train_loader)
        if not planned or batches != planned or self._updates != planned:
            self._numeric_event("update_mismatch", epoch=epoch + 1, planned=planned,
                                batches=batches, actual=self._updates)
            raise RuntimeError("Unexpected optimizer update count")
        for name, tensors in (
            ("model", self.model.state_dict().values()),
            ("optimizer", (v for state in self.optimizer.state.values() for v in state.values())),
        ):
            checks = [torch.isfinite(v).all().to(self.device) for v in tensors
                      if torch.is_tensor(v) and v.is_floating_point()]
            if checks and not torch.stack(checks).all():
                self._numeric_event("nonfinite_state", epoch=epoch + 1, source=name)
                raise FloatingPointError(f"Nonfinite {name} state after epoch {epoch + 1}")
        self._numeric_event("updates", epoch=epoch + 1, planned=planned, actual=self._updates)

    def _setup_directories(self) -> None:
        for k in ("OUTPUT_DIR", "CHECKPOINT_DIR", "LOG_DIR", "RESULT_DIR"):
            Path(self.config[k]).mkdir(parents=True, exist_ok=True)

    def _setup_optimizer(self) -> None:
        tr = self.config["TRAINING"]
        opt = tr.get("optimizer", "AdamW")
        lr = float(tr.get("learning_rate", 1e-3))
        wd = float(tr.get("weight_decay", 0.0))
        if opt == "AdamW":
            self.optimizer = optim.AdamW(self.model.parameters(), lr=lr, weight_decay=wd)
        elif opt == "Adam":
            self.optimizer = optim.Adam(self.model.parameters(), lr=lr, weight_decay=wd)
        else:
            raise ValueError(f"Unknown optimizer: {opt}")

    def _setup_scheduler(self) -> None:
        tr = self.config["TRAINING"]
        sched = tr.get("scheduler", "CosineAnnealingWarmRestarts")
        if sched == "CosineAnnealingWarmRestarts":
            self.scheduler = optim.lr_scheduler.CosineAnnealingWarmRestarts(
                self.optimizer,
                T_0=int(tr.get("T_0", 10)),
                T_mult=2,
                eta_min=float(tr.get("min_lr", 1e-6)),
            )
        else:
            self.scheduler = None

    def _resume_from_checkpoint(self, ckpt_path: str) -> None:
        """从 checkpoint 恢复模型、优化器、scheduler 和训练状态。"""
        ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=True)
        if self.config.get("FORMAL"):
            from .epoch_state import restore_formal
            return restore_formal(self, ckpt, Path(ckpt_path))
        from .b1_options import require_match
        strict_b1 = require_match(getattr(self, 'config', {}), ckpt)
        if strict_b1 and self._reset_feminine_head:
            raise ValueError('A B1 resume requires all trained heads')
        logger.info(f"Resuming from checkpoint: {ckpt_path}")

        # 模型权重
        state_dict = ckpt["model_state_dict"]
        if self._reset_feminine_head:
            # 过滤掉 03Feminine head 的权重，让该 head 保持随机初始化
            filtered = {k: v for k, v in state_dict.items() if "03Feminine" not in k}
            n_removed = len(state_dict) - len(filtered)
            logger.info(f"  Reset Feminine head: removed {n_removed} keys from state_dict, "
                         "Feminine head will use random init.")
            state_dict = filtered
        self.model.load_state_dict(state_dict, strict=strict_b1)
        logger.info("  Model weights loaded.")
        if "optimizer_state_dict" in ckpt:
            try:
                self.optimizer.load_state_dict(ckpt["optimizer_state_dict"])
                logger.info("  Optimizer state loaded.")
            except Exception as e:
                logger.warning(f"  Could not load optimizer state: {e}. Using fresh optimizer.")

        # scheduler 状态
        if self.scheduler is not None and "scheduler_state_dict" in ckpt and ckpt["scheduler_state_dict"] is not None:
            try:
                self.scheduler.load_state_dict(ckpt["scheduler_state_dict"])
                logger.info("  Scheduler state loaded.")
            except Exception as e:
                logger.warning(f"  Could not load scheduler state: {e}. Using fresh scheduler.")

        # 训练状态
        self.start_epoch = int(ckpt.get("epoch", -1)) + 1
        self.best_val_loss = float(ckpt.get("best_val_loss", ckpt.get("metrics", {}).get("val_loss", float("inf"))))
        self.best_val_r = float(ckpt.get("best_val_r", ckpt.get("metrics", {}).get("pearson_r", -float("inf"))))
        # F39: patience 必须恢复，不能归零。
        # 归零会让"中断后续训"比"不中断"多训 patience 个 epoch，改变该折的训练预算，
        # 使同一折两次运行结果不可比，论文里 patience=100 的说法也不再成立。
        # 旧 ckpt（F39 之前）没有该字段，退回 0 并明确告警，提醒该折预算已失真。
        if "patience_counter" in ckpt:
            self.patience_counter = int(ckpt["patience_counter"])
        else:
            self.patience_counter = 0
            logger.warning(
                "  [F39] checkpoint 未记录 patience_counter（F39 之前保存的权重），"
                "本次续训的早停预算会偏长；若非必要请从头训练该折。"
            )

        logger.info(f"  Resuming from epoch {self.start_epoch} "
                    f"(best_val_r={self.best_val_r:.4f}, best_val_loss={self.best_val_loss:.4f}, "
                    f"patience_counter={self.patience_counter})")

    @staticmethod
    def _maybe_normalize_target_score(target_score: torch.Tensor) -> torch.Tensor:
        if target_score.max() > 1.5:
            return target_score / 10.0
        return target_score

    def _get_target_from_batch(self, batch: Dict) -> torch.Tensor:
        """从 batch 中获取 target。多头时返回 (B, N)，单头时返回 (B, 1)。"""
        if self._multi_head and "attribute_scores" in batch:
            return batch["attribute_scores"].to(self.device, non_blocking=True)
        return batch["preference_score"].to(self.device, non_blocking=True)

    def _get_lab_point_from_batch(self, batch: Dict) -> Optional[torch.Tensor]:
        """A13/A14/A15: 每个样本的 lab_values(i_point,:)，(B, 3)。NaN 置 0，由 mask 控制。"""
        lp = batch.get("lab_point", None)
        if lp is None:
            return None
        lp = lp.to(self.device, non_blocking=True)
        return torch.nan_to_num(lp, nan=0.0)

    def _get_skin_mask_from_batch(self, batch: Dict) -> Optional[torch.Tensor]:
        """B2: batch 里的 skin_mask (B,1,H,W) → device；没有则 None（不启用加权池化）。"""
        sm = batch.get("skin_mask", None)
        if sm is None:
            if self.config.get("FORMAL") and self.config.get("PRIOR_SKIN_MASK_POOL"):
                raise ValueError(f"B2 mask missing in batch: {batch.get('original_name')}")
            return None
        return sm.to(self.device, non_blocking=True)

    def _get_center_from_batch(self, batch: Dict) -> Optional[torch.Tensor]:
        """A9/A13/A14/A15: 中心 GT (B,3*N)。delta 通道改为 lab_center - lab_values(i_point,:)。"""
        # A13 修正: 每属性各自的 lab_center（toMax_gt_{attr}.xlsx 的 L*a*b*），不再 repeat 同一份
        if self._multi_head and "attribute_lab" in batch:
            lab = batch["attribute_lab"].to(self.device, non_blocking=True)      # (B, 3*N)
            if self._delta_lab:
                lp = self._get_lab_point_from_batch(batch)
                if lp is None:
                    raise KeyError("LAB_DELTA_CHANNELS!=none 但 batch 里没有 lab_point")
                n = len(self._attribute_names)
                lp_exp = lp.repeat(1, n).to(self.device)                        # (B, 3*N)
                dm = self._delta_mask.to(self.device).repeat(n)                 # (3*N,)
                lab = lab - lp_exp * dm
            return torch.nan_to_num(lab, nan=0.0)

        L = batch.get("preference_L", None)
        center = batch.get("preference_center", None)
        if L is None or center is None:
            return None
        L = L.to(self.device, non_blocking=True)                        # (B, 1)
        ab = center.to(self.device, non_blocking=True)                   # (B, 2)
        lab = torch.cat([L, ab], dim=1)                                  # (B, 3) = lab_center
        if self._delta_lab:
            lp = self._get_lab_point_from_batch(batch)
            if lp is None:
                raise KeyError("LAB_DELTA_CHANNELS!=none 但 batch 里没有 lab_point，"
                               "请检查 LAB_POINT_CSV / 改动清单 2c-2e")
            lab = lab - lp * self._delta_mask.to(self.device)            # 选定通道变 delta
        lab = torch.nan_to_num(lab, nan=0.0)
        # multi-head: replicate for each attr
        if self._multi_head and lab.shape[1] == 3:
            lab = lab.repeat(1, len(self._attribute_names))             # (B, 3*N)
        return lab

    def _get_center_mask_from_batch(self, batch: Dict) -> Optional[torch.Tensor]:
        """A9: 中心 GT 的 mask，NaN → mask=0。"""
        # A13 修正: 每属性 GT 的逐通道 mask
        if self._multi_head and "attribute_lab" in batch:
            lab = batch["attribute_lab"].to(self.device, non_blocking=True)      # (B, 3*N)
            mask = torch.isfinite(lab).float()
            if self._delta_lab:
                lp = batch.get("lab_point", None)
                if lp is not None:
                    n = len(self._attribute_names)
                    lp_exp = lp.to(self.device).repeat(1, n)
                    dm = self._delta_mask.to(self.device).repeat(n)
                    need = dm * (~torch.isfinite(lp_exp)).float()
                    mask = mask * (1.0 - need)
            return mask

        L = batch.get("preference_L", None)
        center = batch.get("preference_center", None)
        if L is None or center is None:
            return None
        L = L.to(self.device, non_blocking=True)
        ab = center.to(self.device, non_blocking=True)
        lab = torch.cat([L, ab], dim=1)                                  # (B, 3)
        mask = torch.isfinite(lab).float()                               # 1=valid, 0=NaN
        if self._delta_lab:
            lp = batch.get("lab_point", None)
            if lp is not None:
                lp = lp.to(self.device, non_blocking=True)
                # delta 通道若 lab_values 是 NaN，则该通道不参与 loss
                need = self._delta_mask.to(self.device) * (~torch.isfinite(lp)).float()
                mask = mask * (1.0 - need)
        if self._multi_head:
            mask = mask.repeat(1, len(self._attribute_names))           # (B, 3*N)
        return mask

    def _compute_loss(self, pred_logits, target_score, attr_mask,
                      pred_centers=None, target_center=None, center_mask=None):
        """Unified loss: score loss + optional center loss."""
        loss, loss_dict = self.criterion(pred_logits, target_score, attr_mask)
        if pred_centers is not None and target_center is not None:
            # raw 通道沿用 MS-CMAN 的 /128；delta 通道用 LAB_DELTA_SCALE（按通道）
            if self._delta_lab:
                base = torch.where(self._delta_mask > 0,
                                   self._delta_scale,
                                   torch.full_like(self._delta_scale, 128.0))
                scale = base.repeat(pred_centers.shape[1] // 3).to(pred_centers.device)
            else:
                scale = 128.0
            # 7.6（复核修正）：只有「启用 ΔLab 的通道」（delta_mask>0）才去截断；
            #   普通 lab_center（无 delta_lab 或 delta_mask=0 的通道）保持旧的双边 clamp，
            #   以免改变历史普通中心消融的行为（审计指出默认不截断影响过大）。
            do_clip = bool(self.config.get("LAB_DELTA_DISABLE_CLIP", True))
            if not self._delta_lab:
                # 纯 lab_center 路径：完全保持旧行为（缩放 + 双边 clamp）
                pred_centers = torch.clamp(pred_centers / scale, -1.0, 1.0)
                target_center = torch.clamp(target_center / scale, -1.0, 1.0)
            else:
                # 先缩放
                pred_scaled = pred_centers / scale
                target_scaled = target_center / scale
                if do_clip:
                    # 对「未启用 ΔLab 的通道」保持旧 clamp；ΔLab 通道不截断
                    _dm = self._delta_mask.to(pred_scaled.device).repeat(pred_scaled.shape[1] // 3)
                    _dm = _dm.view(1, -1).expand_as(pred_scaled)
                    pred_scaled = torch.where(_dm > 0, pred_scaled,
                                              torch.clamp(pred_scaled, -1.0, 1.0))
                    target_scaled = torch.where(_dm > 0, target_scaled,
                                                torch.clamp(target_scaled, -1.0, 1.0))
                else:
                    pred_scaled = torch.clamp(pred_scaled, -1.0, 1.0)
                    target_scaled = torch.clamp(target_scaled, -1.0, 1.0)
                pred_centers = pred_scaled
                target_center = target_scaled
            center_l1 = self.center_l1(pred_centers, target_center)      # (B, 3*N)
            if center_mask is not None:
                n_valid = center_mask.sum().clamp_min(1)
                center_loss = (center_l1 * center_mask).sum() / n_valid
            else:
                center_loss = center_l1.mean()
            # λ₂=1.5 matching MS-CMAN
            center_weight = float(self.config.get("LOSS", {}).get("center_weight", 1.5))
            loss = loss + center_weight * center_loss
            loss_dict["center"] = float(center_loss.item())
        return loss, loss_dict

    def _keep_frozen_backbones_eval(self) -> None:
        """7.1：冻结的编码器必须保持 eval（防 Dropout / BN 统计在 model.train() 后被改写）。

        审计复核要点：只对**编码器本体**（backbone_raw.backbone / stream.backbone）做 eval，
        不要对 holder（backbone_raw）做 eval —— holder 里还挂着可训练的 proj 层
        （Linear+BN+ReLU+Dropout），把 holder 置 eval 会把投影层的 BN/Dropout 也切到评估模式。
        """
        for mod_name in ("face_stream", "global_stream"):
            stream = getattr(self.model, mod_name, None)
            if stream is None:
                continue
            candidates = []
            branch = getattr(stream, "rgb_branch", None)
            if branch is not None:
                raw = getattr(branch, "backbone_raw", None)
                if raw is not None:
                    # ViT/Swin/CLIP/MobileNet: raw 本身是 backbone（可能有 .backbone 子属性）
                    # ResNet50/EfficientNet: raw 是 nn.Sequential（没有 .backbone 属性）
                    # → 如果 raw 有 .backbone 就取它（timm 编码器），否则用 raw 自己
                    enc = getattr(raw, "backbone", None)
                    candidates.append(enc if enc is not None else raw)
            gb = getattr(stream, "backbone", None)
            if gb is not None:
                candidates.append(gb)
            for enc in candidates:
                if enc is None:
                    continue
                params = list(enc.parameters())
                if params and not any(p.requires_grad for p in params):
                    enc.eval()

    def train_epoch(self, epoch: int) -> Dict[str, float]:
        guarded = self.config.get("PAIR_NUMERIC_GUARD", False)
        if guarded and self.scaler:
            raise RuntimeError("Paired updates require FP32")
        if self._updates is not None:
            self._updates = 0
        self.model.train()
        self._keep_frozen_backbones_eval()
        total_loss = 0.0
        score_loss_sum = 0.0
        pearson_loss_sum = 0.0
        center_loss_sum = 0.0        # A13/A14/A15: 便于监控 center 分支
        num_batches = 0

        progress = tqdm(self.train_loader, desc=f"Epoch {epoch}", disable=not sys.stdout.isatty())
        for batch_idx, batch in enumerate(progress):
            if batch is None or batch.get("face_rgb") is not None and batch["face_rgb"].shape[0] == 0:
                continue
            if guarded:
                keys = batch["original_name"]
                if epoch == batch_idx == 0:
                    self.first_keys = list(keys)
                def event(kind, **info):
                    self._numeric_event(kind, epoch=epoch + 1, batch=batch_idx + 1, keys=keys,
                                        valid=batch["attribute_mask"].sum(0).tolist(), **info)
                def fail(kind):
                    event(kind)
                    self.optimizer.zero_grad(set_to_none=True)
                    raise FloatingPointError(f"{kind} epoch={epoch+1} batch={batch_idx+1}")
                counts = batch["attribute_mask"].sum(0)
                if not counts.any():
                    fail("no_valid_scores")
                if self._updates is not None and self.criterion.pearson_weight > 0:
                    short = (counts < self.criterion.pearson_min_samples).nonzero().flatten().tolist()
                    if short:
                        event("insufficient_for_pearson", heads=short)
            face_rgb = batch["face_rgb"].to(self.device, non_blocking=True)
            global_rgb = batch.get("global_rgb", face_rgb).to(self.device, non_blocking=True)
            target_score = self._get_target_from_batch(batch)
            attr_mask = batch.get("attribute_mask", None)
            if attr_mask is not None:
                attr_mask = attr_mask.to(self.device, non_blocking=True)
            stat_features = batch.get("stat_features", None)
            if stat_features is not None:
                stat_features = stat_features.to(self.device, non_blocking=True)
            face_uv = None if str(self.config.get("MODEL_VARIANT", "v1")).lower().strip() == "v3" else batch["face_uv"].to(self.device, non_blocking=True)

            self.optimizer.zero_grad(set_to_none=True)

            if self._lab_center:
                model_out = self.model(face_rgb, face_uv, global_rgb, stat_features=stat_features,
                        lab_point=self._get_lab_point_from_batch(batch) if self._lab_vec else None,
                        skin_mask=self._get_skin_mask_from_batch(batch))
                pred_logits, pred_centers = model_out
                target_center = self._get_center_from_batch(batch)
                center_mask = self._get_center_mask_from_batch(batch)
            else:
                pred_logits = self.model(face_rgb, face_uv, global_rgb, stat_features=stat_features,
                        lab_point=self._get_lab_point_from_batch(batch) if self._lab_vec else None,
                        skin_mask=self._get_skin_mask_from_batch(batch))
                pred_centers = None; target_center = None; center_mask = None

            if guarded and pred_centers is not None and not torch.isfinite(pred_centers).all():
                fail("nonfinite_centers")
            if guarded and not torch.isfinite(pred_logits).all():
                fail("nonfinite_logits")
            pred_logits = torch.nan_to_num(pred_logits, nan=0.0, posinf=1e6, neginf=-1e6)

            if self.scaler:
                with autocast():
                    loss, loss_dict = self._compute_loss(pred_logits, target_score, attr_mask, pred_centers, target_center, center_mask)
                # F31: 必须在 backward 之前判断。旧顺序是先 backward 再 continue，
                # NaN/Inf 梯度已经写进参数，continue 只是跳过了记账。
                if not torch.isfinite(loss):
                    if guarded:
                        fail("nonfinite_loss")
                    self.nonfinite_batches += 1
                    logger.warning(f"[nonfinite] batch {batch_idx+1} loss={float(loss)} -> skip (no param update)")
                    self.optimizer.zero_grad(set_to_none=True)
                    self._drop_optimizer_state_if_nonfinite()
                    continue
                self.scaler.scale(loss).backward()
                self.scaler.unscale_(self.optimizer)
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), float(self.config["TRAINING"].get("gradient_clip", 1.0)))
                self.scaler.step(self.optimizer)
                self.scaler.update()
            else:
                loss, loss_dict = self._compute_loss(pred_logits, target_score, attr_mask, pred_centers, target_center, center_mask)
                # F31: 同上，先判再 backward
                if not torch.isfinite(loss):
                    if guarded:
                        fail("nonfinite_loss")
                    self.nonfinite_batches += 1
                    logger.warning(f"[nonfinite] batch {batch_idx+1} loss={float(loss)} -> skip (no param update)")
                    self.optimizer.zero_grad(set_to_none=True)
                    self._drop_optimizer_state_if_nonfinite()
                    continue
                if guarded and self.criterion.skipped_corr:
                    event("pearson_skipped", heads=self.criterion.skipped_corr)
                loss.backward()
                try:
                    torch.nn.utils.clip_grad_norm_(self.model.parameters(),
                        float(self.config["TRAINING"].get("gradient_clip", 1.0)),
                        error_if_nonfinite=bool(guarded))
                except RuntimeError as exc:
                    if guarded:
                        event("gradient_rejected", error=str(exc))
                        self.optimizer.zero_grad(set_to_none=True)
                    raise
                self.optimizer.step()

            total_loss += float(loss.item())
            score_loss_sum += float(loss_dict.get("score", 0.0))
            pearson_loss_sum += float(loss_dict.get("pearson", 0.0))
            center_loss_sum += float(loss_dict.get("center", 0.0))
            num_batches += 1

            pearson_r = 1.0 - float(loss_dict.get("pearson", 0.0))
            progress.set_postfix(loss=f"{float(loss.item()):.4f}", r=f"{pearson_r:.4f}")
            if progress.disable and (batch_idx == 0 or (batch_idx + 1) % max(1, len(self.train_loader) // 5) == 0):
                logger.info(f"  Batch {batch_idx+1}/{len(self.train_loader)} loss={float(loss.item()):.4f} r={pearson_r:.4f}")

        if self._updates is not None:
            self._verify_updates(epoch, num_batches)
        if self.scheduler is not None:
            self.scheduler.step(epoch + 1)

        if num_batches == 0:
            return {"loss": float("inf"), "score_loss": float("inf"), "pearson_loss": float("inf")}

        return {
            "loss": total_loss / num_batches,
            "score_loss": score_loss_sum / num_batches,
            "pearson_loss": pearson_loss_sum / num_batches,
            "center_loss": center_loss_sum / num_batches,
        }

    def _metric_inputs(self, logits, targets, batch):
        if self.config.get("PAIR_NUMERIC_GUARD") and self._multi_head:
            names = self._attribute_names
            index = names.index("01Preference") if "01Preference" in names else 0
            keep = batch["attribute_mask"][:, index].to(self.device) > 0.5
            return logits[keep, index:index + 1], targets[keep, index:index + 1]
        if self._multi_head and logits.shape[1] > 1:
            return logits[:, :1], targets[:, :1] if targets.ndim == 2 else targets
        return logits, targets

    def _check_eval_output(self, output, batch, stage):
        if self.config.get("PAIR_NUMERIC_GUARD"):
            tensors = output if isinstance(output, tuple) else (output,)
            if any(not torch.isfinite(value).all() for value in tensors):
                self._numeric_event("nonfinite_output", stage=stage, keys=batch["original_name"])
                raise FloatingPointError(f"Nonfinite {stage} predictions")

    @torch.no_grad()
    def validate(self) -> Dict[str, float]:
        self.model.eval()
        losses = []
        all_pred = []
        all_tgt = []

        for batch in self.val_loader:
            face_rgb = batch["face_rgb"].to(self.device, non_blocking=True)
            global_rgb = batch.get("global_rgb", face_rgb).to(self.device, non_blocking=True)
            target_score = self._get_target_from_batch(batch)
            stat_features = batch.get("stat_features", None)
            if stat_features is not None:
                stat_features = stat_features.to(self.device, non_blocking=True)
            face_uv = None if str(self.config.get("MODEL_VARIANT", "v1")).lower().strip() == "v3" else batch["face_uv"].to(self.device, non_blocking=True)

            model_out = self.model(face_rgb, face_uv, global_rgb, stat_features=stat_features,
                        lab_point=self._get_lab_point_from_batch(batch) if self._lab_vec else None,
                        skin_mask=self._get_skin_mask_from_batch(batch))
            pred_logits = model_out[0] if self._lab_center else model_out
            self._check_eval_output(model_out, batch, "validation")
            if not self.config.get("PAIR_NUMERIC_GUARD"):
                pred_logits = torch.nan_to_num(pred_logits, nan=0.0, posinf=1e6, neginf=-1e6)
            # F02: 验证损失也必须带 mask，否则未测属性的 0.0 目标会把 val_loss 打脏
            val_attr_mask = batch.get("attribute_mask", None)
            if val_attr_mask is not None:
                val_attr_mask = val_attr_mask.to(self.device, non_blocking=True)
            loss, _ = self.criterion(pred_logits, target_score, val_attr_mask)
            if torch.isfinite(loss):
                losses.append(float(loss.item()))
            elif self.config.get("PAIR_NUMERIC_GUARD"):
                self._numeric_event("nonfinite_val_loss", keys=batch["original_name"])
                raise FloatingPointError("Nonfinite validation loss")

            pred_for_metrics, tgt_for_metrics = self._metric_inputs(pred_logits, target_score, batch)
            if not tgt_for_metrics.numel():
                continue
            all_pred.append(torch.sigmoid(pred_for_metrics).cpu())
            all_tgt.append(self._maybe_normalize_target_score(tgt_for_metrics).cpu())

        if not losses or not all_pred:
            return {"val_loss": float("inf"), "mae": float("nan"), "pearson": float("nan")}

        ps = torch.cat(all_pred, dim=0).numpy()
        ts = torch.cat(all_tgt, dim=0).numpy()
        metrics = evaluate_scores(ps, ts)
        metrics["val_loss"] = float(np.mean(losses))
        return metrics

    def _is_improved(self, val_m: Dict[str, float]) -> bool:
        """F02: 择优判据 = val_Pearson_r（01Preference head）。

        旧实现用 `val_loss`，而 `val_loss = score_loss + pearson_weight·(1-r)`，
        量级被 3(1-r) 主导，等于"隐式按 r 选模"且被未测属性的 0.0 目标污染。
        没有可用的 r（val 集为空 / 只有 1 个样本）时判为"未改进"。
        """
        cur_r = float(val_m.get("pearson_r", float("nan")))
        return bool(np.isfinite(cur_r)) and cur_r > self.best_val_r

    def train(self) -> None:
        num_epochs = int(self.config["TRAINING"].get("num_epochs", 1))
        patience = int(self.config["TRAINING"].get("early_stopping_patience", 20))
        interval = int(self.config["TRAINING"].get("checkpoint_interval", 100))

        # F39: 若 start_epoch >= num_epochs（例如 resume 时已达上限），循环不执行，
        # 这两个变量必须先有定义，否则写 DONE 标记时会 UnboundLocalError。
        epoch = self.start_epoch - 1
        formal = self.config.get("FORMAL", False)
        early_stopped = formal and self.patience_counter >= patience
        for epoch in range(self.start_epoch, self.start_epoch if early_stopped else num_epochs):
            if formal:
                from .epoch_state import seed_epoch, commit_epoch
                seed_epoch(self, epoch)
            train_m = self.train_epoch(epoch)
            val_m = self.validate()

            logger.info(
                f"Epoch {epoch+1}/{num_epochs} "
                f"train_loss={train_m['loss']:.4f} val_loss={val_m['val_loss']:.4f} "
                f"mae={val_m.get('mae', float('nan')):.4f} "
                f"val_r={val_m.get('pearson_r', float('nan')):.4f} "
                f"best_val_r={self.best_val_r:.4f}"
            )

            if self.writer:
                self.writer.add_scalar("Train/Loss", train_m["loss"], epoch)
                self.writer.add_scalar("Val/Loss", val_m["val_loss"], epoch)
                if "mae" in val_m:
                    self.writer.add_scalar("Val/MAE", val_m["mae"], epoch)
                if "pearson_r" in val_m:
                    self.writer.add_scalar("Val/Pearson", val_m["pearson_r"], epoch)

            improved = self._is_improved(val_m)
            if improved:
                self.best_val_r = float(val_m["pearson_r"])
                self.best_val_loss = float(val_m["val_loss"])   # 仅记录，不再当判据
                self.patience_counter = 0
                if not formal:
                    self._save_best(epoch, {**val_m, "selected_by": "val_pearson_r"})
            else:
                self.patience_counter += 1

            if formal:
                commit_epoch(self, epoch, val_m, improved)
            elif interval and (epoch + 1) % interval == 0:
                self._save_checkpoint(epoch, val_m)

            if self.patience_counter >= patience:
                logger.info("Early stopping triggered.")
                early_stopped = True
                break

        if self.writer:
            self.writer.close()

        if formal and (not np.isfinite(self.best_val_r) or not getattr(self, "_best_sha", None)):
            raise RuntimeError("No finite validated best checkpoint")
        # F39: 训练结束写完成标记。
        # 只看 best_model.pth 是否存在无法区分「训完」与「训到一半崩了」——
        # 训练过程中每个 val_r 提升的 epoch 都会覆盖 best_model.pth。
        # 这个文件是唯一可靠的"本折已完成"信号，供给 run_loso*.sh 判断 SKIP / RESUME。
        self._write_done_marker(
            last_epoch=epoch,
            num_epochs=num_epochs,
            early_stopped=early_stopped,
            patience=patience,
        )

    def _drop_optimizer_state_if_nonfinite(self) -> None:
        """F40: 跳过 NaN batch 时清掉 Adam 的 NaN 动量。

        F31 只跳过了本步的 param update，但 AdamW 的 exp_avg / exp_avg_sq 若已经进过
        NaN，后续每个 step 都会把参数推向 NaN —— 表现为"从此每批都 NaN，训练假死"。
        这里检测到动量里出现非有限值就整体重置该参数的状态（等价于重新 warm-up）。
        """
        st = getattr(self.optimizer, "state", None)
        if not st:
            return
        dropped = 0
        for k in list(st.keys()):
            vals = st[k]
            bad = False
            for vv in vals.values():
                if torch.is_tensor(vv) and not torch.isfinite(vv).all():
                    bad = True
                    break
            if bad:
                del st[k]
                dropped += 1
        if dropped:
            logger.warning(f"[nonfinite] dropped NaN optimizer state for {dropped} tensors")

    def _write_done_marker(self, last_epoch: int, num_epochs: int,
                           early_stopped: bool, patience: int) -> None:
        """F39: 写 results/TRAINING_DONE.json，作为「本折已训完」的唯一判据。"""
        try:
            result_dir = Path(self.config["RESULT_DIR"])
            result_dir.mkdir(parents=True, exist_ok=True)
            payload = {
                "finished": True,
                "last_epoch": int(last_epoch) + 1,        # 1-based，与日志一致
                "num_epochs": int(num_epochs),
                "early_stopped": bool(early_stopped),
                "patience": int(patience),
                "final_patience_counter": int(self.patience_counter),
                "best_val_r": float(self.best_val_r),
                "best_val_loss": float(self.best_val_loss),
                "git_hash": str(self._fingerprint(self.config).get("git_hash", "")),
                "resumed_from_epoch": int(self.start_epoch),
            }
            with open(result_dir / "TRAINING_DONE.json", "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            logger.info(f"[F39] TRAINING_DONE.json written "
                        f"(epochs={payload['last_epoch']}, early_stopped={early_stopped})")
        except Exception as e:  # noqa: BLE001
            if self.config.get("FORMAL"):
                raise
            logger.warning(f"[F39] failed to write TRAINING_DONE.json: {e}")

    @staticmethod
    def _fingerprint(config: Dict) -> Dict[str, object]:
        """F10: 记录"这份权重是哪版代码 / 哪套配置 / 哪份划分"训出来的。

        旧 checkpoint 只有 config，没有 git hash 与 split 指纹 ⇒ 无法回答
        "表里的数字对应哪个权重、哪个代码版本"（F21/F22 都卡在这上面）。
        """
        import hashlib
        import subprocess

        fp: Dict[str, object] = {
            "git_hash": "unknown",
            "attribute_names": config.get("ATTRIBUTE_HEAD_NAMES"),
            "nan_handling": config.get("NAN_HANDLING"),
            "split_strategy": config.get("SPLIT_STRATEGY"),
            "model_variant": config.get("MODEL_VARIANT"),
            "model_backbone": config.get("MODEL_BACKBONE", ""),
            "ablation_fusion_type": config.get("ABLATION_FUSION_TYPE"),
        }
        try:
            out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                 cwd=str(Path(__file__).resolve().parents[1]),
                                 capture_output=True, timeout=5)
            if out.returncode == 0:
                fp["git_hash"] = out.stdout.decode("utf-8", "replace").strip()
        except Exception:  # noqa: BLE001
            pass
        split_path = config.get("SPLIT_EXPORT_PATH")
        if split_path and Path(str(split_path)).is_file():
            fp["split_sha256"] = hashlib.sha256(Path(str(split_path)).read_bytes()).hexdigest()[:16]
            fp["split_path"] = str(split_path)
        return fp

    def _collect_pretrained_info(self) -> dict:
        """7.1：把各骨干的 pretrained_info（来源/哈希）收集起来写进 checkpoint。"""
        out = {}
        for stream_name in ("face_stream", "global_stream"):
            stream = getattr(self.model, stream_name, None)
            if stream is None:
                continue
            branch = getattr(stream, "rgb_branch", None)
            holders = []
            if branch is not None:
                if getattr(branch, "backbone_raw", None) is not None:
                    holders.append(("face_rgb", branch.backbone_raw))
            if getattr(stream, "backbone", None) is not None:
                holders.append(("global", stream.backbone))
            for tag, holder in holders:
                pi = getattr(holder, "pretrained_info", None)
                if isinstance(pi, dict):
                    out[tag] = {k: (v if not isinstance(v, (bytes, bytearray)) else "<bytes>")
                                for k, v in pi.items()}
        return out

    def _checkpoint(self, epoch, metrics):
        return {
            "pretrained_info": self._collect_pretrained_info(),
            "epoch": epoch,
            "model_state_dict": self.model.state_dict(),
            "optimizer_state_dict": self.optimizer.state_dict(),
            "scheduler_state_dict": self.scheduler.state_dict() if self.scheduler else None,
            "config": self.config,
            "fingerprint": self._fingerprint(self.config),
            "metrics": metrics,
            # F39: 早停计数必须一并落盘，否则续训时 patience 归零会让该折多训 patience 个 epoch
            "patience_counter": int(getattr(self, "patience_counter", 0)),
            "best_val_r": float(getattr(self, "best_val_r", -float("inf"))),
            "best_val_loss": float(getattr(self, "best_val_loss", float("inf"))),
        }

    def _save_best(self, epoch: int, metrics: Dict[str, float]) -> None:
        ckpt = self._checkpoint(epoch, metrics)
        ckpt_path = Path(self.config["CHECKPOINT_DIR"]) / "best_model.pth"
        torch.save(ckpt, ckpt_path)

        metrics_path = Path(self.config["RESULT_DIR"]) / "best_metrics.json"
        # F30: 把死 head 一并落盘，避免下游把随机权重的指标当成模型能力
        payload = dict(metrics)
        payload["untrained_heads"] = list(getattr(self, "untrained_heads", []))
        payload["head_coverage"] = dict(getattr(self, "head_coverage", {}))
        with open(metrics_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

    def _save_checkpoint(self, epoch: int, metrics: Dict[str, float]) -> None:
        ckpt_path = Path(self.config["CHECKPOINT_DIR"]) / f"checkpoint_epoch_{epoch+1}.pth"
        torch.save(self._checkpoint(epoch, metrics), ckpt_path)

    @torch.no_grad()
    def test(self) -> Dict[str, float]:
        ckpt_path = Path(self.config["CHECKPOINT_DIR"]) / "best_model.pth"
        if not ckpt_path.is_file():
            raise FileNotFoundError(ckpt_path)
        if self.config.get("FORMAL"):
            from .epoch_state import file_sha
            if file_sha(ckpt_path) != self._best_sha:
                raise ValueError("Best checkpoint changed before test")
        if ckpt_path.exists():
            ckpt = torch.load(ckpt_path, map_location=self.device, weights_only=True)
            from .b1_options import require_match
            require_match(self.config, ckpt)
            self.model.load_state_dict(ckpt["model_state_dict"], strict=True)

        self.model.eval()
        all_pred = []
        all_tgt = []
        for batch in self.test_loader:
            face_rgb = batch["face_rgb"].to(self.device, non_blocking=True)
            global_rgb = batch.get("global_rgb", face_rgb).to(self.device, non_blocking=True)
            target_score = self._get_target_from_batch(batch)
            stat_features = batch.get("stat_features", None)
            if stat_features is not None:
                stat_features = stat_features.to(self.device, non_blocking=True)
            face_uv = None if str(self.config.get("MODEL_VARIANT", "v1")).lower().strip() == "v3" else batch["face_uv"].to(self.device, non_blocking=True)
            model_out = self.model(face_rgb, face_uv, global_rgb, stat_features=stat_features,
                        lab_point=self._get_lab_point_from_batch(batch) if self._lab_vec else None,
                        skin_mask=self._get_skin_mask_from_batch(batch))
            # A9/A13/A14/A15: center head 存在时 model 返回 (scores, centers)，这里只取 scores
            self._check_eval_output(model_out, batch, "test")
            pred_logits = model_out[0] if isinstance(model_out, tuple) else model_out

            pred_for_metrics, tgt_for_metrics = self._metric_inputs(pred_logits, target_score, batch)
            if not tgt_for_metrics.numel():
                continue
            all_pred.append(torch.sigmoid(pred_for_metrics).cpu())
            all_tgt.append(self._maybe_normalize_target_score(tgt_for_metrics).cpu())

        ps = torch.cat(all_pred, dim=0).numpy() if all_pred else np.array([])
        ts = torch.cat(all_tgt, dim=0).numpy() if all_tgt else np.array([])
        metrics = evaluate_scores(ps, ts)

        out_path = Path(self.config["RESULT_DIR"]) / "test_metrics.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2, ensure_ascii=False)

        return metrics
