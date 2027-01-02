#!/usr/bin/env bash
# Two independent tmux queues for the approved fix1 code snapshot.
set -eo pipefail
D=/root/autodl-tmp
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source /root/miniconda3/etc/profile.d/conda.sh
conda activate deepskin
out="$PWD/_local/pair30_formal_fix1"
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
exec >>"$out/logs/$arch.queue.log" 2>&1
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
  echo "$(date -Is) BEGIN $i $name $log"
  python -B -u -m icme30.paired run "${args[@]}" --index "$i" "${extra[@]}" > "$log" 2>&1 || { tail -40 "$log"; exit 1; }
  test -s "$dir/result.json"
  echo "$(date -Is) DONE $i $name"
done <<< "$jobs"
echo "$(date -Is) finished all $arch"
