#!/usr/bin/env bash
# Template check only. No training, inference, checkpoint selection or output creation.
set -eo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/activate_template.sh"
set -u
case "${1:-quick}" in
    quick) ;;
    full)
        (cd "$DATA" && sha256sum --quiet -c deepskin_runtime/assets.sha256)
        echo "Full asset checksums OK"
        ;;
    *) echo "Expected quick or full" >&2; exit 2 ;;
esac
(cd "$DATA" && sha256sum --quiet -c deepskin_runtime/code.sha256)
python -m pip check
tmux -V
HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 python -B - <<'PY'
import os, sys, json
from pathlib import Path
import cv2, openpyxl, torch, torchvision, timm
from icme30.paired import version
from predict_p.data.phase1 import Phase1
from predict_p.data.dataset import create_data_loaders
from predict_p import train, trainer
from predict_p.transfer import methods

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

base = Path(os.environ["DATA"])
gt = Path(os.environ["GT"])
require(gt.samefile(base / "gt/toMax_gt.xlsx"), "GT alias mismatch")
require(version(gt.parent) == "0011d74d2f27eadd02c2f527a0f1cf1a3d33e9c441ce718a2b55c08ceef7e0fc", "GT fingerprint")
wb = openpyxl.load_workbook(gt, read_only=True)
keys = [r[0] for ws in wb for r in ws.iter_rows(min_row=2, max_col=1, values_only=True)]
wb.close()
require(len(keys) == len(set(keys)) == 23100, "master key count")
for folder, suffix in (("rendered_face", "_face.jpg"), ("rendered_2max", ".jpg")):
    expected = {k[:4] + "/" + k + suffix for k in keys}
    root = base / folder
    actual = {d.name + "/" + e.name for d in root.iterdir() if d.is_dir()
              for e in os.scandir(d) if e.is_file() and e.name.endswith(".jpg")}
    require(actual == expected, f"{folder} missing {len(expected-actual)} extra {len(actual-expected)}")
for mode in ("lut_only", "cat16"):
    Phase1("_local/phase1", mode)
for name in ("mobilenet_v3_small-047dcff4.pth", "resnet50-0676ba61.pth"):
    require((Path(torch.hub.get_dir()) / "checkpoints" / name).is_file(), name)
require(any(Path(os.environ["HF_HOME"]).glob("hub/models--timm--vit_base_patch16_224.*/snapshots/*/model.safetensors")), "ViT")
require(torch.cuda.is_available(), "CUDA unavailable")
x = torch.ones((64, 64), device="cuda")
require((x @ x).eq(64).all().item(), "CUDA multiplication")
print(json.dumps(dict(python=sys.version.split()[0], torch=torch.__version__,
    torchvision=torchvision.__version__, timm=timm.__version__, gpu=torch.cuda.get_device_name(),
    cuda=torch.version.cuda, keys=len(keys), gt_books=11, phase1="OK")))
PY
echo "DeepSkin v3 template OK"
