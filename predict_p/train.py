"""
predict_p training entrypoint (standalone project).

This project predicts only p (score), and removes the statistical stream entirely.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import torch


def _ensure_repo_on_path() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

def _apply_model_variant_overrides(config: dict) -> None:
    variant = str(config.get("MODEL_VARIANT", "v1")).lower().strip()
    config["MODEL_VARIANT"] = variant

    if variant == "v1":
        return

    model_name = str(config.get("MODEL_NAME", "predict_p"))
    if model_name == "predict_p":
        model_name = f"predict_p_{variant}"
        config["MODEL_NAME"] = model_name

        output_root = Path(str(config["OUTPUT_ROOT"]))
        output_dir = output_root / model_name
        config["OUTPUT_DIR"] = str(output_dir)
        config["CHECKPOINT_DIR"] = str(output_dir / "checkpoints")
        config["LOG_DIR"] = str(output_dir / "logs")
        config["RESULT_DIR"] = str(output_dir / "results")


# 人种配置映射
# key: race, value: {test_male_model, valid_female_r_prefixes, model_ids}
_RACE_CONFIG = {
    "CA": {
        "test_male": "m02",        # test = m02全部图片
        "valid_female_r_prefixes": ["f02rrs02", "f02rrs04"],  # valid = f02r的rs02+rs04
        "model_ids": ["01", "02", "03"],  # CA: {f/m}01-03
    },
    "AS": {
        "test_male": "m05",
        "valid_female_r_prefixes": ["f05rrs02", "f05rrs04"],
        "model_ids": ["04", "05", "06"],  # AS: {f/m}04-06
    },
    "SA": {
        "test_male": "m08",
        "valid_female_r_prefixes": ["f08rrs02", "f08rrs04"],
        "model_ids": ["07", "08"],  # SA: {f/m}07-08
    },
    "AF": {
        "test_male": "m09",
        "valid_female_r_prefixes": ["f09rrs02", "f09rrs04"],
        "model_ids": ["09", "10"],  # AF: {f/m}09-10
    },
}


def _apply_race_overrides(config: dict, race: str) -> None:
    """覆盖配置为按人种分组训练模式。
    
    设置:
    - SPLIT_STRATEGY = "manual_prefix"
    - TEST_PREFIXES = [test模特的全部前缀]
    - VALID_PREFIXES = [同人种女性r的固定场景]
    - MODEL_NAME 改为 predict_p_{race}
    - SPLIT_EXPORT_PATH 指向输出目录
    """
    rc = _RACE_CONFIG[race]
    test_male = rc["test_male"]
    valid_f_prefixes = rc["valid_female_r_prefixes"]
    
    # 构建 test 前缀：test模特的 i+r 全部场景
    # i 场景: {m}XXih3k, {m}XXih4k, ..., {m}XXimd65 (21个)
    # r 场景: {m}XXrrs01 ... {m}XXrrs14 (14个)
    i_scenes = ["h3k", "h4k", "h5k", "h6k", "h7k", "h8k", "hd65",
                "l3k", "l4k", "l5k", "l6k", "l7k", "l8k", "ld65",
                "m3k", "m4k", "m5k", "m6k", "m7k", "m8k", "md65"]
    r_scenes = [f"rs{s:02d}" for s in range(1, 15)]
    
    test_prefixes = []
    for s in i_scenes:
        test_prefixes.append(f"{test_male}i{s}")
    for s in r_scenes:
        test_prefixes.append(f"{test_male}r{s}")
    
    config["SPLIT_STRATEGY"] = "manual_prefix"
    config["TEST_PREFIXES"] = test_prefixes
    config["VALID_PREFIXES"] = valid_f_prefixes
    # manual_prefix 策略下，用编号过滤限制在人种范围内（前缀精确控制 train/val/test 分配）
    config["TRAIN_IDS"] = rc["model_ids"]
    config["TEST_IDS"] = rc["model_ids"]
    
    # 修改输出目录
    model_name = f"predict_p_{race}"
    config["MODEL_NAME"] = model_name
    output_root = Path(str(config["OUTPUT_ROOT"]))
    output_dir = output_root / model_name
    config["OUTPUT_DIR"] = str(output_dir)
    config["CHECKPOINT_DIR"] = str(output_dir / "checkpoints")
    config["LOG_DIR"] = str(output_dir / "logs")
    config["RESULT_DIR"] = str(output_dir / "results")
    config["SPLIT_EXPORT_PATH"] = str(output_dir / "split_result.xlsx")


def _apply_loso_overrides(config: dict, race: str, fold_model: str, holdout_scene: str = None) -> None:
    """身份隔离的 leave-one-model-out 覆盖。

    fold_model 形如 "f05" / "m09"（不带 i/r 后缀）：
      - 该模特成为唯一 test 身份（全部 35 个场景）；
      - 该模特的 1 个场景（{tag}r{rs02}）成为 val —— 留出身份，绝不来自 train 身份；
      - 同 race 内其余所有身份作为 train（无身份泄漏）。
    """
    import re as _re

    m = _re.match(r"^([fm])(\d{2})$", str(fold_model).strip().lower())
    if not m:
        raise ValueError(f"--fold-model 需形如 f05 / m09，收到: {fold_model}")
    gender, num = m.group(1), m.group(2)
    tag = f"{gender}{num}"          # f05
    rc = _RACE_CONFIG[race]
    if num not in rc["model_ids"]:
        raise ValueError(f"fold-model {tag} 不属于 race {race}（该 race 编号为 {rc['model_ids']}）")

    i_scenes = ["h3k", "h4k", "h5k", "h6k", "h7k", "h8k", "hd65",
                "l3k", "l4k", "l5k", "l6k", "l7k", "l8k", "ld65",
                "m3k", "m4k", "m5k", "m6k", "m7k", "m8k", "md65"]
    r_scenes = [f"rs{s:02d}" for s in range(1, 15)]

    test_prefixes = [f"{tag}i{s}" for s in i_scenes] + [f"{tag}r{s}" for s in r_scenes]

    hs = (holdout_scene or "rs02").strip()
    # original_name = "<prefix>_<NN>"，prefix 已含 i/r，例如 m08rrs02。
    # dataset 的 manual_prefix 规则是 test 优先，所以留出场景必须从 TEST_PREFIXES 移除，
    # 否则该场景被 test 吞掉、val 变空集（2026-12-10 实测）。
    valid_prefixes = [f"{tag}r{hs}"]
    test_prefixes = [p for p in test_prefixes if p not in valid_prefixes]

    config["SPLIT_STRATEGY"] = "manual_prefix"
    config["TEST_PREFIXES"] = test_prefixes
    config["VALID_PREFIXES"] = valid_prefixes
    config["TRAIN_IDS"] = rc["model_ids"]
    config["TEST_IDS"] = rc["model_ids"]

    model_name = f"predict_p_{race}_{tag}"
    config["MODEL_NAME"] = model_name
    output_root = Path(str(config["OUTPUT_ROOT"]))
    output_dir = output_root / model_name
    config["OUTPUT_DIR"] = str(output_dir)
    config["CHECKPOINT_DIR"] = str(output_dir / "checkpoints")
    config["LOG_DIR"] = str(output_dir / "logs")
    config["RESULT_DIR"] = str(output_dir / "results")
    config["SPLIT_EXPORT_PATH"] = str(output_dir / "split_result.xlsx")
    config["SPLIT_MODE"] = f"loso:{tag}"
    config["LOSO_FOLD_MODEL"] = tag


def _apply_loso_strict_overrides(config: dict, race: str, fold_model: str,
                                 inner_fold: str = None) -> None:
    """7.4：严格 LOSO —— 外层留出身份的全部 35 个场景只做 test，不参与选模。

    与旧 _apply_loso_overrides 的区别：
      - 旧：留出身份的 rs02 作 val（= 用测试身份的标签选 epoch），其余 34 场景测试。
      - 新（loso_strict）：留出身份的 35 个场景**全部**作 test（1,155 张）；
        验证集从**训练身份**里取一个内层折（inner_fold 的 rs02 场景，默认自动取第一个
        训练身份），不碰外层留出身份的标签。

    内层折默认 = 该 race 身份池里除 fold_model 之外的第 1 个身份。
      CA/AS：5 个内层折；SA/AF：3 个内层折。
    """
    import re as _re
    m = _re.match(r"^([fm])(\d{2})$", str(fold_model).strip().lower())
    if not m:
        raise ValueError(f"--fold-model 需形如 f05 / m09，收到: {fold_model}")
    tag = f"{m.group(1)}{m.group(2)}"
    rc = _RACE_CONFIG[race]
    if m.group(2) not in rc["model_ids"]:
        raise ValueError(f"fold-model {tag} 不属于 race {race}（该 race 编号为 {rc['model_ids']}）")

    # 该 race 的身份池（每个编号有两个性别 f/m）
    pool = [f"{g}{n}" for n in rc["model_ids"] for g in ("f", "m")]
    train_ids = [t for t in pool if t != tag]
    if not train_ids:
        raise ValueError(f"race {race} 只有 1 个身份，无法做 loso_strict")

    inner = (inner_fold or train_ids[0]).strip().lower()
    if inner not in train_ids:
        raise ValueError(f"--inner-fold {inner_fold} 必须是训练身份 {train_ids} 之一（不能等于外层留出 {tag}）")
    if inner == tag:
        raise ValueError("--inner-fold 不能等于 --fold-model（会把外层测试身份当验证用）")

    i_scenes = ["h3k", "h4k", "h5k", "h6k", "h7k", "h8k", "hd65",
                "l3k", "l4k", "l5k", "l6k", "l7k", "l8k", "ld65",
                "m3k", "m4k", "m5k", "m6k", "m7k", "m8k", "md65"]
    r_scenes = [f"rs{s:02d}" for s in range(1, 15)]

    # test = 留出身份全部 35 场景（含 rs02，不再从 test 里挪走任何场景）
    test_prefixes = [f"{tag}i{s}" for s in i_scenes] + [f"{tag}r{s}" for s in r_scenes]
    # val = 内层训练身份的 1 个场景（rs02），绝不来自留出身份
    valid_prefixes = [f"{inner}rrs02"]
    test_prefixes = [p for p in test_prefixes if p not in valid_prefixes]
    # 7.4 复核修正：内层验证身份必须**整段排除出训练**（不只是把它的 rs02 放进 val）。
    # 否则该身份的其余 34 个场景仍在 train → 训练和验证共享同一个身份（审计指出的
    # "CA 留出 m02 时 train/val 共用 f01"）。EXCLUDE_PREFIXES 让这些前缀不进 train。
    # 内层验证场景 f"{inner}rrs02" 本身要留给 val（不能放进 exclude，否则 val 被吃成空）
    exclude_prefixes = [p for p in ([f"{inner}i{s}" for s in i_scenes]
                                    + [f"{inner}r{s}" for s in r_scenes])
                        if p not in set(valid_prefixes)]

    config["SPLIT_STRATEGY"] = "manual_prefix"
    config["TEST_PREFIXES"] = test_prefixes
    config["VALID_PREFIXES"] = valid_prefixes
    config["EXCLUDE_PREFIXES"] = exclude_prefixes
    config["TRAIN_IDS"] = rc["model_ids"]
    config["TEST_IDS"] = rc["model_ids"]

    model_name = f"predict_p_{race}_{tag}"
    config["MODEL_NAME"] = model_name
    output_root = Path(str(config["OUTPUT_ROOT"]))
    output_dir = output_root / model_name
    config["OUTPUT_DIR"] = str(output_dir)
    config["CHECKPOINT_DIR"] = str(output_dir / "checkpoints")
    config["LOG_DIR"] = str(output_dir / "logs")
    config["RESULT_DIR"] = str(output_dir / "results")
    config["SPLIT_EXPORT_PATH"] = str(output_dir / "split_result.xlsx")
    config["SPLIT_MODE"] = f"loso_strict:{tag}"
    config["LOSO_FOLD_MODEL"] = tag
    config["LOSO_INNER_FOLD"] = inner


def main(argv=None, *, config_only=False):
    _ensure_repo_on_path()

    from predict_p.config import Config
    from predict_p.trainer import Trainer

    parser = argparse.ArgumentParser(description="predict_p training entrypoint")
    parser.add_argument("--model-variant", choices=["v1", "v2", "v3"], default=None, help="Select model variant")
    parser.add_argument(
        "--rgb-backbone",
        choices=["simple_cnn", "resnet50", "efficientnet_b0",
                 "mobilenet_v3_small", "mobilenet_v3_large",
                 "vit_b_16", "swin_t", "clip_vit_b32"],
        default=None,
        help="Face RGB backbone. simple_cnn=lightweight(no pretrain), "
             "resnet50/efficientnet_b0=torchvision(pretrained), "
             "mobilenet_v3_small/large=torchvision(pretrained), "
             "vit_b_16/swin_t=timm(frozen by default), "
             "clip_vit_b32=open_clip(frozen by default)",
    )
    parser.add_argument(
        "--global-backbone",
        choices=["simple_cnn", "resnet50", "mobilenet_v3_small", "mobilenet_v3_large", "efficientnet_b0"],
        default=None,
        help="Global image backbone",
    )
    parser.add_argument(
        "--freeze-backbone",
        action="store_true",
        default=False,
        help="Freeze face RGB backbone (only train head + fusion + global). "
             "Recommended for ViT/CLIP backbones.",
    )
    parser.add_argument(
        "--no-pretrained",
        action="store_true",
        help="Disable torchvision pretrained weights (ignored for simple_cnn)",
    )
    # 7.1：显式区分「权重来源」与「是否更新编码器」
    parser.add_argument(
        "--rgb-weights",
        choices=["auto", "imagenet", "random"],
        default="auto",
        help="7.1: 权重来源。auto=沿用旧规则（resnet50 自动开预训练，其余按 config 默认）；"
             "imagenet=强制开启预训练（对 ViT/Swin/CLIP 也生效，缺权重即报错）；"
             "random=强制随机初始化（与 --freeze-backbone 组合即「冻结随机权重」诊断组）。",
    )
    parser.add_argument(
        "--num-workers",
        type=int,
        default=None,
        help="DataLoader num_workers (override config.DATALOADER.num_workers)",
    )
    parser.add_argument(
        "--prefetch-factor",
        type=int,
        default=None,
        help="DataLoader prefetch_factor (only when num_workers>0)",
    )
    parser.add_argument(
        "--persistent-workers",
        action="store_true",
        help="Enable persistent_workers for DataLoader (only when num_workers>0)",
    )
    parser.add_argument(
        "--race",
        choices=["CA", "AS", "SA", "AF"],
        default=None,
        help="Train on a specific race subset (CA/AS/SA/AF). Overrides split strategy to manual_prefix.",
    )
    parser.add_argument(
        "--split-mode",
        choices=["legacy", "loso", "loso_strict"],
        default="legacy",
        help="legacy = 原划分（test=mXX 全场景, val=fXX 两场景）；"
             "loso = 身份隔离 leave-one-model-out（需配合 --fold-model）",
    )
    parser.add_argument(
        "--fold-model",
        type=str,
        default=None,
        help="--split-mode loso 时指定留出的模特，形如 f05 / m09（不带 i/r）",
    )
    parser.add_argument(
        "--inner-fold",
        type=str,
        default=None,
        help="7.4: --split-mode loso_strict 时，用哪个训练身份做内层验证（默认自动取训练池第一个）",
    )
    parser.add_argument(
        "--holdout-scene",
        type=str,
        default="rs02",
        help="--split-mode loso 时，留出模特的哪个场景作 val（默认 rs02）",
    )
    parser.add_argument(
        "--data-root",
        type=str,
        default=None,
        help="Override data root directory (e.g., /root/autodl-tmp). "
             "Will set FACE_RGB_ROOT=<data-root>/rendered_face, "
             "FACE_UV_ROOT=<data-root>/rendered_face_uv, "
             "GLOBAL_RGB_ROOT=<data-root>/rendered_2max, "
             "GT_EXCEL_PATH=<data-root>/gt/Preference_non_model_gt.xlsx",
    )
    parser.add_argument(
        "--gt-excel",
        type=str,
        default=None,
        help="Override GT Excel file path directly (e.g., .../toMax_gt.xlsx). "
             "If --data-root is also set, this takes priority.",
    )
    parser.add_argument(
        "--output-root",
        type=str,
        default=None,
        help="Override output root directory (e.g., /root/autodl-tmp/deepskin/predict_p/output)",
    )
    parser.add_argument(
        "--resume",
        type=str,
        default=None,
        help="Resume training from a checkpoint file (e.g., /path/to/best_model.pth). "
             "Loads model weights, optimizer/scheduler states, and continues from the saved epoch.",
    )
    parser.add_argument(
        "--reset-feminine-head",
        action="store_true",
        default=False,
        help="When resuming with --resume, reset the Feminine (03Feminine) head weights to random init "
             "while keeping all other heads and backbone intact. Use this when Feminine GT was previously "
             "missing and fell back to 0.5, corrupting the Feminine head.",
    )
    parser.add_argument(
        "--nan-handling",
        type=str,
        default="loss_mask",
        choices=["loss_mask"],
        help="缺失属性 GT 的处理方式（audit F28：只剩 loss_mask）。 "
             "target 填 0.0 + mask 0，该位置对 loss 与梯度贡献为 0，样本本身保留。 "
             "旧选项 fallback_0.5 / skip_sample 已删除，因为论文 §5.2.1 只定义了逐头掩码。",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Override batch_size in TRAINING config (useful for OOM with large backbones)",
    )
    # ========== Ablation 参数 ==========
    parser.add_argument(
        "--ablation-face-only",
        action="store_true",
        default=False,
        help="Ablation-1: Remove GlobalStream, face features go directly to head.",
    )
    parser.add_argument(
        "--ablation-fusion-type",
        type=str,
        choices=["gated", "concat", "se_gated", "cross_attn", "true_cross_attn"],
        default=None,
        help="Ablation-2: Fusion type. 'gated' (default), 'concat' (simple concat+MLP), "
             "'se_gated' (SE recalibration + gated), 'cross_attn' (bidirectional cross-attention), "
             "'true_cross_attn' (token-level bidirectional cross-attention).",
    )
    parser.add_argument(
        "--ablation-stat-stream",
        action="store_true",
        default=False,
        help="Ablation-5 (Statistical Stream): Enable scene/portrait metadata stream. "
             "Extracts scene type, CCT, illuminance, ethnicity, gender from original_name "
             "and fuses with visual features before prediction head. "
             "Default: disabled (matches STIM-CNN baseline).",
    )
    parser.add_argument(
        "--ablation-lab-center",
        action="store_true",
        default=False,
        help="A9: Add Lab color center regression heads (3-dim L*a*b* per attribute). "
             "GT loaded from toMax_gt_{attr}.xlsx L*/a*/b* columns. "
             "Values (50,0,0) treated as NaN via loss_mask.",
    )
    parser.add_argument(
        "--ablation-lab-vec",
        action="store_true",
        default=False,
        help="A13/A14/A15: 额外输入 fit_table.lab_values(i_point,:)（3 维，按 original_name 查表）。",
    )
    parser.add_argument(
        "--lab-point-csv",
        type=str,
        nargs="?",                 # 允许只写 flag 不写值（$LAB 为空时不再报 expected one argument）
        const="/root/autodl-tmp/peggy/lab_point_by_name.csv",
        default=None,
        help="gen_lab_point_csv.py 生成的 lab_point_by_name.csv 路径"
             "（省略或留空时用 /root/autodl-tmp/peggy/lab_point_by_name.csv）。",
    )
    parser.add_argument(
        "--ablation-delta-lab",
        action="store_true",
        default=False,
        help="A13/A14: center 头回归 delta = lab_center - lab_values(i_point,:)。",
    )
    parser.add_argument(
        "--lab-delta-channels",
        type=str,
        choices=["none", "L", "ab", "Lab"],
        default=None,
        help="L=A14(仅 L* delta) / Lab=A13(全通道 delta) / none=A15(直接回归 lab_center)。",
    )
    parser.add_argument(
        "--lab-delta-scale",
        type=str,
        default=None,
        help="delta 通道的归一化尺度，逗号分隔三通道，默认 '2,8,10'；raw 通道仍用 128。",
    )
    parser.add_argument(
        "--ablation-loss-type",
        type=str,
        choices=["mse", "bce_smooth_l1"],
        default=None,
        help="A10: Loss function type. "
             "'mse' = MSE + Pearson (default, STIM-CNN baseline). "
             "'bce_smooth_l1' = BCE+SmoothL1 + L1(center) + Pearson (MS-CMAN style).",
    )
    # Ablation-3: 直接用 --rgb-backbone resnet50 --global-backbone resnet50，无需额外参数
    # ===================================
    parser.add_argument(
        "--exp-name",
        type=str,
        default=None,
        help="Experiment sub-directory name under OUTPUT_ROOT. "
             "E.g., 'multi_head' -> checkpoints saved to OUTPUT_ROOT/multi_head/predict_p_SA/checkpoints/",
    )
    parser.add_argument(
        "--multi-head",
        action="store_true",
        default=False,
        help="Enable multi-head mode: parallel ScoreHeads sharing feature extractor.",
    )
    parser.add_argument(
        "--multi-head-loss-mask",
        action="store_true",
        default=False,
        help="Combined convenience flag: enables --multi-head with all 10 attributes "
             "and --nan-handling loss_mask in one step. "
             "Equivalent to: --multi-head --attributes all --nan-handling loss_mask. "
             "When False, falls back to original single-head logic.",
    )
    parser.add_argument(
        "--attributes",
        type=str,
        default=None,
        help="Comma-separated attribute serials to train (e.g., '01Preference,02Attractiveness,03Feminine'). "
             "Use 'all' for all 10 attributes. Only effective when --multi-head is set.",
    )
    parser.add_argument(
        "--attribute-gt-dir",
        type=str,
        default=None,
        help="Directory containing toMax_gt_*.xlsx files for multi-head training.",
    )
    from predict_p.b1_options import add_options, configure
    add_options(parser)
    parser.add_argument('--seed', type=int, default=None)
    parser.add_argument("--mask-root", help="B2 scene mask directory")
    args = parser.parse_args(argv)

    config = Config.get_config_dict()
    # 云端数据路径覆盖
    if args.data_root is not None:
        data_root = Path(args.data_root)
        config["FACE_RGB_ROOT"] = str(data_root / "rendered_face")
        config["FACE_UV_ROOT"] = str(data_root / "rendered_face_uv")
        config["GLOBAL_RGB_ROOT"] = str(data_root / "rendered_2max")
        # 样本清单：优先 toMax_gt.xlsx（现用），退回旧命名 Preference_non_model_gt.xlsx
        _gt_cands = [data_root / "gt" / "toMax_gt.xlsx",
                     data_root / "gt" / "Preference_non_model_gt.xlsx"]
        config["GT_EXCEL_PATH"] = str(next((p for p in _gt_cands if p.is_file()), _gt_cands[0]))
    if args.gt_excel is not None:
        config["GT_EXCEL_PATH"] = str(Path(args.gt_excel))
    if args.output_root is not None:
        config["OUTPUT_ROOT"] = str(Path(args.output_root))
        # 重新推导 output/checkpoint/log/result 目录（model_variant 和 race 后续可能还会改）
        # 这里先设 OUTPUT_ROOT，后续 _apply_race_overrides 会根据 OUTPUT_ROOT 重新设置子目录
    if args.model_variant is not None:
        config["MODEL_VARIANT"] = args.model_variant
    if args.rgb_backbone is not None:
        config["MODEL"]["face_stream"]["rgb_backbone"] = args.rgb_backbone
        if args.rgb_backbone == "simple_cnn":
            config["MODEL"]["face_stream"]["rgb_pretrained"] = False
    if args.global_backbone is not None:
        config["MODEL"]["global_stream"]["backbone"] = args.global_backbone
        if args.global_backbone == "simple_cnn":
            config["MODEL"]["global_stream"]["pretrained"] = False
    # Phase 0: freeze_backbone 逻辑 —— 通过 --freeze-backbone 参数控制
    # 默认: ViT/Swin/CLIP 自动 freeze; simple_cnn/MobileNet/resnet 不 freeze
    # --freeze-backbone 显式指定时，对所有 backbone 生效
    if bool(args.freeze_backbone):
        config["MODEL"]["face_stream"]["freeze_backbone"] = True
    else:
        # 自动检测: ViT/Swin/CLIP 默认冻结
        _fn_backbone = str(config["MODEL"]["face_stream"].get("rgb_backbone", ""))
        if _fn_backbone in ("vit_b_16", "swin_t", "clip_vit_b32"):
            config["MODEL"]["face_stream"]["freeze_backbone"] = True
        else:
            config["MODEL"]["face_stream"]["freeze_backbone"] = False
    if bool(args.no_pretrained):
        config["MODEL"]["face_stream"]["rgb_pretrained"] = False
        config["MODEL"]["global_stream"]["pretrained"] = False
    if args.batch_size is not None:
        config["TRAINING"]["batch_size"] = int(args.batch_size)

    # ========== Ablation 配置覆盖 ==========
    if bool(args.ablation_face_only):
        config["ABLATION_FACE_ONLY"] = True
    if args.ablation_fusion_type is not None:
        config["ABLATION_FUSION_TYPE"] = str(args.ablation_fusion_type)
    if bool(args.ablation_stat_stream):
        config["ABLATION_STAT_STREAM"] = True
    if bool(args.ablation_lab_center):
        config["ABLATION_LAB_CENTER"] = True
    if bool(args.ablation_lab_vec):
        config["ABLATION_LAB_VEC"] = True
    if args.lab_point_csv:
        config["LAB_POINT_CSV"] = str(Path(args.lab_point_csv))
    # 兜底：开了 lab_vec 但 config 里没有可用路径时，用默认查表文件
    if bool(args.ablation_lab_vec) and not config.get("LAB_POINT_CSV"):
        _def_lab = Path("/root/autodl-tmp/peggy/lab_point_by_name.csv")
        if _def_lab.is_file():
            config["LAB_POINT_CSV"] = str(_def_lab)
            print(f"[lab_point] --lab-point-csv 未给出，自动使用 {_def_lab}")
    if bool(args.ablation_delta_lab):
        config["ABLATION_DELTA_LAB"] = True
        config["ABLATION_LAB_CENTER"] = True        # delta 头依赖 A9 的 center head
    if args.lab_delta_channels:
        config["LAB_DELTA_CHANNELS"] = args.lab_delta_channels
    if args.lab_delta_scale:
        config["LAB_DELTA_SCALE"] = str(args.lab_delta_scale)
    if args.ablation_loss_type is not None:
        config["ABLATION_LOSS_TYPE"] = str(args.ablation_loss_type)
    # A10: bce_smooth_l1 mode → Pearson λ=0.7 (MS-CMAN alignment)
    if str(config.get("ABLATION_LOSS_TYPE", "")) == "bce_smooth_l1":
        config.setdefault("LOSS", {})
        config["LOSS"]["pearson_weight"] = 0.7  # MS-CMAN λ₃=0.7
    # Ablation-3: --rgb-backbone resnet50 + --global-backbone resnet50 自动启用 pretrained
    if args.rgb_backbone == "resnet50" or args.global_backbone == "resnet50":
        # resnet50 默认用 pretrained=True（除非显式指定 --no-pretrained）
        if not bool(args.no_pretrained):
            config["MODEL"]["face_stream"]["rgb_pretrained"] = True
            config["MODEL"]["global_stream"]["pretrained"] = True
    # 7.1: ViT / Swin / CLIP 之前从不打开 pretrained（rgb_pretrained 默认 False），
    #      于是「冻结」的是随机初始化权重。这里统一按 --rgb-weights 处理。
    if args.rgb_weights in ("imagenet", "random") and not bool(args.no_pretrained):
        _want = (args.rgb_weights == "imagenet")
        _rb = str(args.rgb_backbone or config["MODEL"]["face_stream"].get("rgb_backbone", ""))
        if _rb != "simple_cnn":
            config["MODEL"]["face_stream"]["rgb_pretrained"] = _want
        _gb = str(args.global_backbone or config["MODEL"]["global_stream"].get("backbone", ""))
        if _gb != "simple_cnn":
            config["MODEL"]["global_stream"]["pretrained"] = _want
    config["RGB_WEIGHTS"] = args.rgb_weights
    # 7.1：拒绝「冻结随机权重」——这是审计复核指出的漏网配置（默认命令仍会产生它）
    _rb_final = str(config["MODEL"]["face_stream"].get("rgb_backbone", ""))
    _pre_final = bool(config["MODEL"]["face_stream"].get("rgb_pretrained", False))
    _frz_final = bool(config["MODEL"]["face_stream"].get("freeze_backbone", False))
    if _frz_final and not _pre_final and _rb_final != "simple_cnn":
        raise SystemExit(
            f"[7.1] 拒绝『冻结随机权重』：rgb_backbone={_rb_final} freeze_backbone=True "
            f"但 rgb_pretrained=False。要么加 --rgb-weights imagenet（加载预训练），"
            f"要么去掉 --freeze-backbone（改为可训练随机权重对照）。"
        )
    # ======================================

    if "DATALOADER" not in config or not isinstance(config["DATALOADER"], dict):
        config["DATALOADER"] = {}
    if args.num_workers is not None:
        config["DATALOADER"]["num_workers"] = int(args.num_workers)
    if args.prefetch_factor is not None:
        config["DATALOADER"]["prefetch_factor"] = int(args.prefetch_factor)
    if bool(args.persistent_workers):
        config["DATALOADER"]["persistent_workers"] = True

    # ========== 实验子目录（F14：必须早于 variant overrides）==========
    # 旧顺序：先 _apply_model_variant_overrides 再改 OUTPUT_ROOT ⇒ v3 的 OUTPUT_DIR
    # 仍指向旧根，`--model-variant v3 --exp-name foo` 会落到 output/predict_p_v3。
    if args.exp_name is not None:
        exp_name = str(args.exp_name).strip()
        if exp_name:
            config["OUTPUT_ROOT"] = str(Path(config["OUTPUT_ROOT"]) / exp_name)
    _apply_model_variant_overrides(config)
    # ==============================================================

    # ========== 人种分组训练覆盖 ==========
    if args.race is not None:
        _apply_race_overrides(config, args.race)
        if args.split_mode == "loso":
            if not args.fold_model:
                raise SystemExit("--split-mode loso 需要同时给 --fold-model（如 f05 / m09）")
            _apply_loso_overrides(config, args.race, args.fold_model, args.holdout_scene)
            print(f"[loso] race={args.race} holdout={args.fold_model} val_scene={args.holdout_scene}")
        elif args.split_mode == "loso_strict":
            if not args.fold_model:
                raise SystemExit("--split-mode loso_strict 需要同时给 --fold-model（如 f05 / m09）")
            _apply_loso_strict_overrides(config, args.race, args.fold_model, args.inner_fold)
            print(f"[loso_strict] race={args.race} holdout={args.fold_model} "
                  f"inner_val={config.get('LOSO_INNER_FOLD')}")
    # =====================================

    # ========== multi-head-loss-mask 组合参数 ==========
    # 一键启用：multi-head + 全部 10 属性 + loss_mask NaN 处理
    if bool(args.multi_head_loss_mask):
        args.multi_head = True
        if args.attributes is None:
            args.attributes = "all"
        args.nan_handling = "loss_mask"
    # =================================================
    
    # ========== 多属性 head 配置 ==========
    if bool(args.multi_head):
        config["MULTI_HEAD"] = True
        # 默认全部 10 个属性
        _ALL_ATTRIBUTES = [
            "01Preference", "02Attractiveness", "03Feminine",
            "04Cooperative", "05Youth", "06Healthy",
            "07Fidelity", "08Harmony", "09Fair", "10Ruddy",
        ]
        if args.attributes is None or str(args.attributes).strip().lower() == "all":
            config["ATTRIBUTE_HEAD_NAMES"] = list(_ALL_ATTRIBUTES)
        else:
            selected = [s.strip() for s in str(args.attributes).split(",") if s.strip()]
            # 验证合法性
            valid_set = set(_ALL_ATTRIBUTES)
            for name in selected:
                if name not in valid_set:
                    logger = logging.getLogger(__name__)
                    logger.warning(f"Unknown attribute: {name}, valid: {_ALL_ATTRIBUTES}")
            config["ATTRIBUTE_HEAD_NAMES"] = [n for n in selected if n in valid_set]

        from predict_p.gt import resolve_gt
        resolve_gt(config, args.gt_excel, args.attribute_gt_dir)
        if args.gt_excel and not args.attribute_gt_dir:
            for name in config["ATTRIBUTE_HEAD_NAMES"]:
                book = Path(config["ATTRIBUTE_GT_DIR"]) / f"toMax_gt_{name}.xlsx"
                if not book.is_file():
                    raise FileNotFoundError(book)

    config["NAN_HANDLING"] = args.nan_handling
    if (config.get("MODEL_VARIANT") == "v3" and config.get("MULTI_HEAD")
            and args.nan_handling == "loss_mask"):
        config["PAIR_NUMERIC_GUARD"] = True
        config["TRAINING"] = dict(config["TRAINING"], mixed_precision=False)
    # ======================================

    log_level_name = str(config.get("LOGGING", {}).get("level", "INFO")).upper()
    log_level = getattr(logging, log_level_name, logging.INFO)
    logging.basicConfig(level=log_level, format="%(asctime)s - %(levelname)s - %(message)s", force=True)

    if args.formal:
        from predict_p.gt import resolve_gt
        resolve_gt(config, args.gt_excel, args.attribute_gt_dir, formal=True)
        if args.reset_feminine_head or args.persistent_workers:
            raise ValueError("Formal runs require reproducible workers and intact heads")
        config["DATALOADER"]["persistent_workers"] = False
        from predict_p.formal import prepare
        prepare(config, args)
    configure(args, config, training=True)
    if args.seed is not None:
        if not 0 <= args.seed < 2**32:
            raise ValueError('--seed must be in [0, 2**32)')
        config['RANDOM_SEED'] = args.seed
    if config_only:
        return config
    torch.manual_seed(config["RANDOM_SEED"])
    np.random.seed(config["RANDOM_SEED"])
    if torch.cuda.is_available():
        torch.cuda.manual_seed(config["RANDOM_SEED"])

    resume_path = str(Path(args.resume)) if args.resume else None
    if args.formal:
        from predict_p.formal import run_directory, finish
        with run_directory(config, resume_path) as folder:
            trainer = Trainer(config, resume_path=resume_path)
            trainer.train()
            trainer.test()
            finish(config, folder, trainer)
        return
    trainer = Trainer(config, resume_path=resume_path, reset_feminine_head=args.reset_feminine_head)
    trainer.train()
    trainer.test()


if __name__ == "__main__":
    main()
