"""Shared guards for ICME module training and evaluation."""
from pathlib import Path


def add_options(parser):
    parser.add_argument('--formal', action='store_true', help='Verify the approved v3 bundle and lock this run')
    parser.add_argument('--color-adapter', choices=['none','cat16','lut_only'], default=None,
                        help='Phase1 measured CAT16, LUT round trip only, or legacy input')
    parser.add_argument('--phase1-dir', help='Directory with measured scenes.csv and both ipv18 LUTs')
    parser.add_argument('--color-residual', action='store_true',
                        help='Optional shared zero-initialized RGB residual on both streams')
    # ---- B2: Skin-Mask Pooling（掩膜加权池化）----
    parser.add_argument('--skin-mask-pool', action='store_true', default=False,
                        help='B2: 用场景级皮肤 mask 对 global 特征做加权池化（默认关）')
    # ---- B3: Illuminant FiLM（光源条件调制）----
    parser.add_argument('--illum-film', action='store_true', default=False,
                        help='B3: 用 11 维 stat_features 对融合特征做 FiLM 调制（默认关）')


def configure(args, cfg, *, training):
    # ---- B2/B3 开关：先记录进 config（不依赖 B1 的 output 约束）----
    if getattr(args, 'skin_mask_pool', False):
        cfg['PRIOR_SKIN_MASK_POOL'] = True
        if cfg.get('FORMAL'):
            if (cfg.get('ABLATION_FACE_ONLY') or cfg.get('ABLATION_FUSION_TYPE') == 'true_cross_attn'
                    or cfg['MODEL']['global_stream']['backbone'] != 'simple_cnn'):
                raise ValueError("Formal B2 requires the SimpleCNN global pooling path")
            root = args.mask_root or (Path(args.data_root)/'mask' if args.data_root else None)
            if not root:
                raise ValueError("Formal B2 requires --mask-root or --data-root")
            cfg['MASK_ROOT'] = str(Path(root).resolve())
    if getattr(args, 'illum_film', False):
        cfg['PRIOR_ILLUMINANT_FILM'] = True
    mode = args.color_adapter or 'none'
    if mode == 'none' and args.phase1_dir:
        raise ValueError('--phase1-dir requires --color-adapter cat16 or lut_only')
    if mode == 'none' and not args.color_residual:
        return
    if cfg['MODEL_VARIANT'] != 'v3' or not args.race or not args.exp_name:
        raise ValueError('B1 requires --model-variant v3 --race ... --exp-name ...')
    root = Path(__file__).resolve().parent/'output'
    out = Path(cfg['OUTPUT_DIR']).resolve()
    if not out.is_relative_to(root) or root.is_symlink() or out == root:
        raise ValueError('B1 output must stay under this project’s predict_p/output')
    if training and not args.resume and out.exists() and any(out.iterdir()):
        raise FileExistsError(f'Refusing to overwrite {out}')
    if mode != 'none':
        from .data.phase1 import Phase1
        if not args.phase1_dir:
            raise ValueError('Missing --phase1-dir')
        cfg['PHASE1_DIR'] = str(Path(args.phase1_dir).resolve())
        cfg['PRIOR_COLOR_ADAPTER'] = mode
        phase = Phase1(cfg['PHASE1_DIR'], mode)
        cfg['B1_SHA'] = phase.sha
        cfg['B1_CACHE_VERSION'] = phase.cache_version
    if args.color_residual:
        cfg['PRIOR_COLOR_RESIDUAL'] = True
    if args.resume or not training:
        import torch
        path = Path(args.resume) if args.resume else Path(cfg['CHECKPOINT_DIR'])/'best_model.pth'
        if not path.is_file():
            raise FileNotFoundError(path)
        require_match(cfg, torch.load(path, map_location='cpu', weights_only=True))


def signature(cfg):
    # B2/B3 也纳入签名（审计 2026-12-21：原签名只看 B1，B2/B3 配置错配查不出来）
    return (cfg.get('PRIOR_COLOR_ADAPTER','none'), cfg.get('PRIOR_COLOR_RESIDUAL',False),
            cfg.get('B1_SHA'), bool(cfg.get('PRIOR_SKIN_MASK_POOL', False)),
            bool(cfg.get('PRIOR_ILLUMINANT_FILM', False)))


def require_match(cfg, checkpoint):
    current, saved = signature(cfg), signature(checkpoint.get('config', {}))
    if current != saved:
        raise ValueError(f'B1 preprocessing mismatch: requested {current}, saved {saved}')
    return current != ('none', False, None, False, False)
