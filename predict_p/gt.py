"""Resolve one GT bundle for the ordinary CLI, dataset and independent export."""
import hashlib
from pathlib import Path

# Approved gt30_pair_fix1 files, verified against the export manifest and inst1.
APPROVED = {
    "toMax_gt.xlsx": "3311403ac7b4718d55d36f8797d537c2a55f1c9df1a586c7d0c9eb09cafabef8",
    "toMax_gt_01Preference.xlsx": "4932ee49c6e9e7209ae0a802ab5f4d2af9e1c95be0d67f519a00a29fe2e32f21",
    "toMax_gt_02Attractiveness.xlsx": "3c4de0c59782b6a8ead5116884231807c819db37b5fe02e84876a28fcae5437d",
    "toMax_gt_03Feminine.xlsx": "37c833b41cf949afb1f5fd53297d96a9e39e998fcf18b6a7ab411973c8cbfa56",
    "toMax_gt_04Cooperative.xlsx": "3d94649dc94471b88a24d0eb8ae4e38e63962d232c5bf9f14dabb861565fc497",
    "toMax_gt_05Youth.xlsx": "0e3e6edd4088787c83f60690c490589f0cbcb0962918cb00eaa229dafa898517",
    "toMax_gt_06Healthy.xlsx": "fb2edbf0dfc5e66cdc7f21b60c464d22b22f57ca26a969f0eeb52bae04bdc2fa",
    "toMax_gt_07Fidelity.xlsx": "ae88aa3893ee36066c4096bce19ab47ef14772ab94037ae10a88ba171f47172b",
    "toMax_gt_08Harmony.xlsx": "cd4e092cb1b5c830d1b986a1c2e339b5f4b20d46f2ddddca89c89e96b52e088a",
    "toMax_gt_09Fair.xlsx": "78c67dd8847ab75a4379535fd03bc76531d80ee3f70b66b020d98f243defa6b6",
    "toMax_gt_10Ruddy.xlsx": "d755a98a785cb92944f5ecb3eb29616769d0d8b868468e923b2363ee1f7b79cb"
}
HEADS = [name[9:-5] for name in APPROVED if name.startswith("toMax_gt_")]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve_gt(cfg, master=None, attributes=None, *, formal=False):
    path = Path(master or cfg["GT_EXCEL_PATH"]).expanduser().resolve()
    folder = Path(attributes).expanduser().resolve() if attributes else path.parent
    cfg.update(GT_EXCEL_PATH=str(path), ATTRIBUTE_GT_DIR=str(folder))
    if not formal:
        return
    if path.name != "toMax_gt.xlsx" or folder != path.parent:
        raise ValueError("Formal GT requires the master and ten heads in one directory")
    if (cfg.get("MODEL_VARIANT") != "v3" or not cfg.get("MULTI_HEAD")
            or cfg.get("ATTRIBUTE_HEAD_NAMES") != HEADS or cfg.get("NAN_HANDLING") != "loss_mask"):
        raise ValueError("Formal runs require v3 and all ten loss_mask heads in canonical order")
    for name, expected in APPROVED.items():
        book = folder / name
        if not book.is_file():
            raise FileNotFoundError(book)
        if digest(book) != expected:
            raise ValueError(f"Unexpected GT content (SHA-256): {book}")
    cfg.update(FORMAL=True, GT_SHA256=dict(APPROVED))
