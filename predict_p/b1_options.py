"""Shared guards for ICME module training and evaluation."""
from pathlib import Path


def add_options(parser):
    parser.add_argument('--color-adapter', choices=['none','cat16','lut_only'], default=None,
                        help='Phase1 measured CAT16, LUT round trip only, or legacy input')
    parser.add_argument('--phase1-dir', help='Directory with measured scenes.csv and both ipv18 LUTs')
    parser.add_argument('--color-residual', action='store_true',
                        help='Optional shared zero-initialized RGB residual on both streams')


def configure(args, cfg, *, training):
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
        cfg['B1_SHA'] = Phase1(cfg['PHASE1_DIR'], mode).sha
    if args.color_residual:
        cfg['PRIOR_COLOR_RESIDUAL'] = True
    if args.resume or not training:
        import torch
        path = Path(args.resume) if args.resume else Path(cfg['CHECKPOINT_DIR'])/'best_model.pth'
        if not path.is_file():
            raise FileNotFoundError(path)
        require_match(cfg, torch.load(path, map_location='cpu', weights_only=True))


def signature(cfg):
    return (cfg.get('PRIOR_COLOR_ADAPTER','none'), cfg.get('PRIOR_COLOR_RESIDUAL',False),
            cfg.get('B1_SHA'))


def require_match(cfg, checkpoint):
    current, saved = signature(cfg), signature(checkpoint.get('config', {}))
    if current != saved:
        raise ValueError(f'B1 preprocessing mismatch: requested {current}, saved {saved}')
    return current != ('none', False, None)
