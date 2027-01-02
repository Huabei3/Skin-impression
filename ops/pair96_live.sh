#!/usr/bin/env bash
# Two independent tmux queues for the approved fix1 code snapshot.
set -eo pipefail
D=/root/autodl-tmp
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin
out="$PWD/_local/pair30_live96"
args=(--gt "$D/gt30_pair_fix1" --data "$D" --out "$out")
set -u
arch=${1:?gated or se_gated}
mode=${2:-list}
case "$arch" in gated|se_gated) ;; *) exit 2;; esac
case "$mode" in list|start|resume) ;; *) exit 2;; esac
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
jobs=$(python -B - "$out" "$arch" <<'PY'
import csv,sys,pathlib,collections
root=pathlib.Path(sys.argv[1])
rows=list(csv.DictReader((root/'pair_plan.csv').open()))
assert len(rows)==len(set(r['run'] for r in rows))==96
for x,y in zip(rows[::2],rows[1::2]):
    assert [x['arch'],y['arch']]==['gated','se_gated']
    assert all(x[k]==y[k] for k in x if k not in ('arch','run'))
    assert x['epochs']=='1000'
for group,n in [('AS',15),('CA',15),('SA',9),('AF',9)]:
    tasks=[(i,r['run']) for i,r in enumerate(rows) if r['race']==group and r['arch']==sys.argv[2]]
    assert len(tasks)==n
    for i,name in tasks: print(i,name)
PY
)
if [[ "$mode" == list ]]; then printf '%s\n' "$jobs"; exit 0; fi
mkdir -p "$out/logs"
exec 9>"$out/logs/$arch.queue.lock"
flock -n 9 || { echo "Already running $arch"; exit 1; }
[[ -t 1 && -t 2 ]] || { echo "Run in an interactive terminal or tmux"; exit 1; }
if pgrep -f "^bash /root/autodl-tmp/stage_pair_fix1/pair96.sh $arch " >/dev/null; then
  echo "Stop the previous $arch queue first"; exit 1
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
  echo "$(date -Is) BEGIN $i $name $log" | tee -a "$out/logs/$arch.queue.log"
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
    return tqdm(iterable,desc=f"Epoch {epoch}/1000",dynamic_ncols=True,**kw)
handler=logging.FileHandler(log,encoding="utf8")
handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
def report(*args,**kwargs):
    t,v=original(*args,**kwargs)
    r=v["r"]
    report.best=max(report.best,r)
    logging.info("Epoch %d/1000 | val 01Preference Pearson r=%.6f | best r=%.6f | n=%d",progress.epoch,r,report.best,len(t))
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
  echo "$(date -Is) DONE $i $name" | tee -a "$out/logs/$arch.queue.log"
done <<< "$jobs"
echo "$(date -Is) finished all $arch"
