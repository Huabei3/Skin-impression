"""Legacy B1 comparisons and opt-in B2 pooling. Prints commands unless --run is given."""
import argparse
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
MODES = {'B0':(), 'B2':(), 'LUT':('lut_only',), 'CAT16':('cat16',),
         'LUT_res':('lut_only','--color-residual'), 'CAT16_res':('cat16','--color-residual')}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-root', type=Path, required=True)
    p.add_argument('--gt-excel', type=Path)
    p.add_argument('--phase1-dir',type=Path, default=ROOT/'_local/phase1')
    p.add_argument('--race',nargs='+', choices=['CA','AS','SA','AF'],required=True)
    p.add_argument('--group',nargs='+',choices=MODES,default=['B0','LUT','CAT16'])
    p.add_argument('--seed',nargs='+',type=int,default=[666])
    p.add_argument('--run',action='store_true')
    p.add_argument('--resume', action='store_true', help='Resume one interrupted task from last.pth')
    args = p.parse_args()
    if args.resume and len(args.group)*len(args.race)*len(args.seed) != 1:
        p.error('Resume exactly one group, race and seed')
    gt = (args.gt_excel or args.data_root/'gt/toMax_gt.xlsx').resolve()
    out = ROOT/'predict_p/output'
    jobs = {}
    if out.resolve() != out:
        raise ValueError('Output must be local to this project')
    for race in args.race:
        for group in args.group:
            flags = MODES[group]
            for seed in args.seed:
                if not 0 <= seed < 2**32:
                    p.error('bad seed')
                name = f'ICME_prior_{group}_v3_legacy_s{seed}'
                dest = out/name/f'predict_p_{race}'
                if dest.resolve() != dest or (dest.exists() and not args.resume) or dest in jobs:
                    raise FileExistsError(f'Duplicate or existing task {dest}')
                cmd = [sys.executable,'-B',str(ROOT/'predict_p/train.py'),'--model-variant','v3',
                       '--formal','--gt-excel',str(gt),'--split-mode','legacy','--multi-head-loss-mask','--race',race,
                       '--rgb-backbone','simple_cnn','--global-backbone','simple_cnn',
                       '--data-root',str(args.data_root.resolve()),'--output-root',str(out),
                       '--exp-name',name,'--num-workers','4','--batch-size','16','--seed',str(seed)]
                if flags:
                    cmd += ['--color-adapter',flags[0],'--phase1-dir',str(args.phase1_dir.resolve()),*flags[1:]]
                if group == 'B2':
                    cmd += ['--skin-mask-pool', '--mask-root', str((args.data_root/'mask').resolve())]
                if args.resume:
                    last = dest/'checkpoints/last.pth'
                    if not last.is_file() or (dest/'COMPLETE.json').exists():
                        raise ValueError(f'No interrupted task at {dest}')
                    cmd += ['--resume', str(last)]
                jobs[dest] = cmd
    if args.run and any(MODES[g] for g in args.group):
        from predict_p.data.phase1 import Phase1
        Phase1(args.phase1_dir)
    for dest,cmd in jobs.items():
        print(shlex.join(cmd),flush=True)
        if args.run:
            subprocess.run(cmd,cwd=ROOT,check=True)
            if not (dest/"COMPLETE.json").is_file():
                raise RuntimeError("Missing formal completion manifest")
            for artifact in ['TRAINING_DONE.json','test_metrics.json']:
                if not (dest/'results'/artifact).is_file():
                    raise RuntimeError(f'{artifact} missing in {dest}')


if __name__=='__main__':
    main()
