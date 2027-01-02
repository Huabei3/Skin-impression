#!/usr/bin/env bash
# Two independent tmux queues for the D24 identity screen.
set -eo pipefail
D=/root/autodl-tmp
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin
out="$PWD/_local/pair30_d24"
args=(--design d24 --gt "$D/gt30_pair_fix1" --data "$D" --out "$out")
set -u
arch=${1:?gated or se_gated}
mode=${2:-list}
case "$arch" in gated|se_gated) ;; *) exit 2;; esac
case "$mode" in list|start|resume) ;; *) exit 2;; esac
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
race=${3:-all}
case "$race" in AS|CA|SA|AF|all|extra) ;; *) exit 2;; esac
jobs=$(python -B - "$out" "$arch" "$race" <<'PY'
import csv,sys,pathlib,collections
root=pathlib.Path(sys.argv[1])
rows=list(csv.DictReader((root/'pair_plan.csv').open()))
assert len(rows)==len(set(r['run'] for r in rows))==24
for x,y in zip(rows[::2],rows[1::2]):
    assert [x['arch'],y['arch']]==['gated','se_gated']
    assert all(x[k]==y[k] for k in x if k not in ('arch','run'))
    assert x['epochs']=='300'
for group,n in [('AS',3),('CA',3),('SA',3),('AF',3)]:
    tasks=[(i,r['run']) for i,r in enumerate(rows) if r['race']==group and r['arch']==sys.argv[2]]
    assert len(tasks)==n
    if sys.argv[3] == "extra":
        if group not in ("CA", "AF"): continue
    elif sys.argv[3] not in ("all",group): continue
    for i,name in tasks: print(i,name)
PY
)
if [[ "$mode" == list ]]; then printf '%s\n' "$jobs"; exit 0; fi
mkdir -p "$out/logs"
queue=$arch
if [[ "$race" == extra ]]; then queue=$arch.extra; fi
exec 9>"$out/logs/$queue.queue.lock"
flock -n 9 || { echo "Already running $arch"; exit 1; }
[[ -t 1 && -t 2 ]] || { echo "Run in an interactive terminal or tmux"; exit 1; }
if pgrep -f "^bash /root/autodl-tmp/stage_pair_fix1/pair96(_live)?[.]sh (gated|se_gated) " >/dev/null; then
  echo "Stop the previous 96-run queue first"; exit 1
fi
echo "$(date -Is) $arch $mode"
trap 'echo "$(date -Is) queue exit code=$? arch=$arch"' EXIT
python -B -c 'import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name())'
while read -r i name; do
  dir="$out/$name"
  if [[ -s "$dir/result.json" ]]; then
    echo "$(date -Is) completed, skipping $i $name"
    continue
  fi
  extra=()
  if [[ -e "$dir" ]]; then
    if [[ "$mode" != resume ]]; then echo "Inspect interrupted run $name before resume"; exit 1; fi
    extra=(--resume)
  fi
  log="$out/logs/${i}_${name}_$(date +%s).log"
  echo "$(date -Is) BEGIN $i $name $log" | tee -a "$out/logs/$queue.queue.log"
  python -B -u -c '
import sys,logging
from pathlib import Path
from icme30 import paired as p
from predict_p import trainer
from tqdm import tqdm
log=Path(sys.argv.pop(1))
original=p.evaluate
def progress(iterable, desc, **kw):
    epoch=int(desc.split()[-1])+1
    progress.epoch=epoch
    if handler not in logging.getLogger().handlers: logging.getLogger().addHandler(handler)
    return tqdm(iterable,desc=f"Epoch {epoch}/300",dynamic_ncols=True,**kw)
handler=logging.FileHandler(log,encoding="utf8")
handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
def report(*args,**kwargs):
    t,v=original(*args,**kwargs)
    r=v["r"]
    report.best=max(report.best,r)
    logging.info("Epoch %d/300 | val 01Preference Pearson r=%.6f | best r=%.6f | n=%d",progress.epoch,r,report.best,len(t))
    return t,v
resume=Path(sys.argv.pop(1))
report.best=float("-inf")
if "--resume" in sys.argv and resume.exists():
    report.best=max(v["r"] for v in p.torch.load(resume,map_location="cpu",weights_only=False)["history"])
trainer.tqdm=progress
p.evaluate=report
p.main()
' "$log" "$dir/resume.pth" run "${args[@]}" --index "$i" "${extra[@]}"
  test -s "$dir/result.json"
  echo "$(date -Is) DONE $i $name" | tee -a "$out/logs/$queue.queue.log"
done <<< "$jobs"
echo "$(date -Is) finished $queue $race"
# A legacy all-race queue exits if it encounters an unfinished CA run.
# After CA+AF, wait for its lock, then cover any untouched identities.
if [[ "$race" == extra ]]; then
  echo "Waiting for original $arch queue before checking remaining runs"
  flock "$out/logs/$arch.queue.lock" true
  exec bash "$PWD/ops/pair24_live.sh" "$arch" start all
fi
