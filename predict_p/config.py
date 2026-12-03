"""
predict_p project configuration (standalone).

This config is intentionally minimal and only contains what predict_p needs.
It is NOT shared with predict_center.
"""

from __future__ import annotations

from pathlib import Path


class Config:
    # ==================== Data paths ====================
    FACE_RGB_ROOT = Path(r"I:\skin_data_2max\rendered_face")
    FACE_UV_ROOT = Path(r"I:\skin_data_2max\rendered_face_uv")
    GLOBAL_RGB_ROOT = Path(r"I:\skin_data_2max\rendered_2max")
    GT_EXCEL_PATH = Path(r"I:\skin_data_2max\gt\Preference_non_model_gt.xlsx")
    # If True, FACE_UV_ROOT contains precomputed UV histograms (C x bins x bins) rather than UV maps.
    FACE_UV_IS_HIST = False

    TRAIN_IDS = None
    TEST_IDS = None

    PROJECT_ROOT = Path(__file__).resolve().parent
    OUTPUT_ROOT = PROJECT_ROOT / "output"
    MODEL_NAME = "predict_p"
    MODEL_VARIANT = "v1"  # "v1" original, "v2" 1ch UV hist (no face attention), "v3" RGB-only (no UV branch)
    OUTPUT_DIR = OUTPUT_ROOT / MODEL_NAME
    CHECKPOINT_DIR = OUTPUT_DIR / "checkpoints"
    LOG_DIR = OUTPUT_DIR / "logs"
    RESULT_DIR = OUTPUT_DIR / "results"

    # ==================== Dataset split ====================
    TRAIN_RATIO = 0.7
    VAL_RATIO = 0.15
    TEST_RATIO = 0.15
    RANDOM_SEED = 666
    SPLIT_STRATEGY = "stable_by_id_hash"
    # F03: True 时，样本级划分（stable_by_id_hash / legacy / by_original_prefix）
    # 会直接 raise，防止"忘写 --race"导致静默身份泄漏。
    STRICT_SPLIT = False
    # F08: 多 head 但 target 只有 1 列时，默认报错（防止"10 个 head 学同一个标签"）。
    # 只有在确实想共享同一标签时才置 True。
    ALLOW_SHARED_TARGET = False
    TEST_SPLIT_SOURCE = "subset"
    # manual_prefix 策略专用：手动指定进入 val/test 的 original_name 前缀列表
    # 前缀格式：从 original_name（如 f08rrs02_01）去掉末尾 _数字 后缀，即 f08rrs02
    # 示例: VALID_PREFIXES = ["f08rrs02", "f08rrs04"]
    VALID_PREFIXES = None   # None 或 [] 表示不手动指定（回退到自动切分）
    TEST_PREFIXES = None    # None 或 [] 表示不手动指定（回退到自动切分）
    # 划分结果导出路径（None 不导出）
    SPLIT_EXPORT_PATH = None  # 例如: OUTPUT_DIR / "split_result.xlsx"

    # ==================== Augmentation ====================
    AUGMENTATION = {
        "horizontal_flip": True,
        "rotation_degree": 10,
        "enable_color_jitter": False,
        "brightness_range": (0.8, 1.2),
        "contrast_range": (0.8, 1.2),
    }

    # ==================== Model ====================
    FACE_INPUT_SIZE = (224, 224)
    # F07: 图像缩放方式。"pad" = 等比缩放后黑色填充（保持长宽比，默认）；
    #      "stretch" = 旧行为（直接拉伸到 224×224，会压扁 4:3 / 16:9 的原图）。
    #      复现 2026-12-03 之前的历史数字时必须显式设为 "stretch"。
    IMAGE_RESIZE_MODE = "pad"

    MODEL = {
        "face_stream": {
            "rgb_backbone": "simple_cnn",  # "simple_cnn"/"resnet50"/"efficientnet_b0"/"mobilenet_v3_small"/"mobilenet_v3_large"/"vit_b_16"/"swin_t"/"clip_vit_b32"
            "rgb_pretrained": False,  # only applies to torchvision backbones
            "rgb_feature_dim": 256,
            "freeze_backbone": False,  # Phase 0: freeze face backbone (auto-enabled for ViT/Swin/CLIP)
            "uv_hist_bins": 64,
            "uv_hist_u_range": [0.0, 1.0],
            "uv_hist_v_range": [0.0, 1.0],
            # When using UV maps (not hist), apply log-ratio transform (log(R/G), log(B/G)) then normalize to [0,1].
            "uv_log_ratio": True,
            "uv_log_clip": 3.0,
            # UV branch expects histogram (flattened) -> MLP by default; set to "cnn" to use conv on (bins,bins).
            "uv_branch_type": "mlp",  # "mlp" or "cnn"
            "uv_mlp_hidden_dims": [512, 256],
            "uv_channels": 2,
            "uv_feature_dim": 128,
            "uv_conv_layers": [32, 64, 128, 128],
        },
        "global_stream": {
            "backbone": "simple_cnn",  # "simple_cnn"/"mobilenet_v3_small"/"mobilenet_v3_large"/"efficientnet_b0"
            "pretrained": False,  # only applies to torchvision backbones
            "feature_dim": 256,
        },
        "fusion": {
            "fusion_dim": 256,
            "dropout": 0.3,
        },
        "prediction_heads": {
            "preference_score": {
                "hidden_dims": [128, 64],
                "output_dim": 1,
            }
        },
    }

    # ==================== Training ====================
    TRAINING = {
        "optimizer": "AdamW",
        "learning_rate": 7e-4,
        "weight_decay": 1e-4,
        "scheduler": "CosineAnnealingWarmRestarts",
        "warmup_epochs": 5,
        "min_lr": 1e-6,
        "T_0": 10,
        "batch_size": 256,
        "num_epochs": 1000,
        "gradient_clip": 1.0,
        "early_stopping_patience": 100,
        "mixed_precision": True,
        "checkpoint_interval": 100,
    }

    # ==================== DataLoader ====================
    # Note (Windows): num_workers>0 can improve throughput but may expose multiprocess issues
    # depending on environment; keep default 0 and override via CLI/config when stable.
    DATALOADER = {
        "num_workers": 0,
        "pin_memory": True,
        "persistent_workers": False,
        "prefetch_factor": 2,
    }

    # ==================== Loss (score-only) ====================
    LOSS = {
        "label_smoothing": 0.01,
        "extreme_weighting": {"enabled": True, "lambda": 2.0, "gamma": 2.0},
        "pearson_weight": 3,
        # F24: Pearson 项参与所需的最小有效样本数（低于此值跳过该项，避免小 batch/低覆盖 head 的 r 爆炸）
        "pearson_min_samples": 8,
        # F11: GT 标度。"auto" = 旧启发式（本列 max>1.5 时 ÷10）；给 10 表示 GT 是 0–10 分制。
        #      云端实测 10 个 toMax_gt_*.xlsx 均为 0–1，故保持 "auto" 行为不变。
        "label_scale": "auto",
    }

    # ==================== Device/Logging ====================
    DEVICE = "cuda"
    LOGGING = {"level": "INFO", "tensorboard": True}

    @classmethod
    def get_config_dict(cls) -> dict:
        cfg = {}
        for key in dir(cls):
            if not key.startswith("_") and key.isupper():
                value = getattr(cls, key)
                if isinstance(value, Path):
                    cfg[key] = str(value)
                elif isinstance(value, dict):
                    cfg[key] = _convert_paths_in_dict(value)
                else:
                    cfg[key] = value
        return cfg


def _convert_paths_in_dict(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out[k] = _convert_paths_in_dict(v)
        elif isinstance(v, Path):
            out[k] = str(v)
        else:
            out[k] = v
    return out
