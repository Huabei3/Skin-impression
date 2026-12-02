"""CFD 二次推理：把 A13 渲染出的 pred_pics 再送回 STIM-CNN，比较 impression score。

思路
----
第一轮（infer_cfd.py --if_render）已经把每张图渲染到"模型预测的 Lab"
  global' = 原图 skin 区 + (pred_Lab - ori_Lab)
本轮把 global' 当成新的 global 分支输入，face 分支用同一 ΔLab 平移后的 face 裁剪，
用**同一个 ckpt** 再算一次 score，直接看 score 有没有往该属性的预测值方向提升。

数据来源（第一轮产物）
  {round1_root}/cfd_predictions.xlsx     → score_{attr}、L*/a*/b*_{attr}、lab_point_*
  {round1_root}/pred_pics/{stem}_{attr}.jpg

输出
  {round1_root}/round2_scores.xlsx       每个 nation 一个 sheet
  每行：original_name, attribute, score_pass1, score_pass2, diff

用法
  python predict_p/infer_cfd_round2.py \
    --round1-root $OUT/ablation_delta_lab_v3_beforelossmask/predict_p_AS \
    --cfd-root /root/autodl-tmp/cfd/Images/CFD \
    --resume $OUT/ablation_delta_lab_v3_beforelossmask/predict_p_AS/checkpoints/best_model.pth
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torchvision.transforms as T
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import predict_p.models.network as N  # noqa: E402
from predict_p.config import Config  # noqa: E402
from predict_p.infer_cfd import lab_to_srgb, resolve_image, srgb_to_lab  # noqa: E402
from predict_p.test_only import ALL_ATTRIBUTES, _apply_model_variant_overrides  # noqa: E402


def build_model(a, device):
    cfg = Config.get_config_dict()
    cfg.update({
        "MODEL_VARIANT": a.model_variant, "MULTI_HEAD": True,
        "ATTRIBUTE_HEAD_NAMES": list(ALL_ATTRIBUTES),
        "ABLATION_LAB_CENTER": True, "ABLATION_LAB_VEC": True,
        "ABLATION_DELTA_LAB": True, "LAB_DELTA_CHANNELS": a.lab_delta_channels.lower(),
        "FACE_INPUT_SIZE": (224, 224),
    })
    cfg.setdefault("MODEL", {}).setdefault("face_stream", {})["rgb_backbone"] = "simple_cnn"
    cfg["MODEL"].setdefault("global_stream", {})["backbone"] = "simple_cnn"
    cfg["MODEL"]["face_stream"]["rgb_pretrained"] = False
    cfg["MODEL"]["global_stream"]["pretrained"] = False
    _apply_model_variant_overrides(cfg)
    model = N.create_model(cfg, model_variant=a.model_variant).to(device)
    state = torch.load(str(a.resume), map_location="cpu")
    sd = state.get("model_state_dict", state)
    missing, unexpected = model.load_state_dict(sd, strict=False)
    missing = [k for k in missing if not k.startswith("criterion")]
    print(f"[ckpt] {Path(a.resume).parent.parent.name} epoch={state.get('epoch')} "
          f"missing={len(missing)} unexpected={len(unexpected)}")
    if missing or unexpected:
        raise SystemExit("ckpt 与 flag 不匹配，已中止")
    model.eval()
    return model, cfg


def shift_lab(img_rgb: np.ndarray, delta: np.ndarray) -> np.ndarray:
    """整幅在 CIELAB 里平移 delta（用于 face 裁剪，保持与 global 一致的色偏）。"""
    lab = srgb_to_lab(img_rgb)
    return lab_to_srgb(lab + delta.reshape(1, 1, 3)).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round1-root", required=True, help="第一轮目录：含 cfd_predictions.xlsx 与 pred_pics/")
    ap.add_argument("--cfd-root", default="/root/autodl-tmp/cfd/Images/CFD")
    ap.add_argument("--resume", required=True)
    ap.add_argument("--model-variant", default="v3")
    ap.add_argument("--lab-delta-channels", default="Lab", choices=["none", "L", "ab", "Lab"])
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--num-workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 行（调试）")
    ap.add_argument("--attrs", default="all", help="只跑某些属性，逗号分隔；默认全部")
    ap.add_argument("--out", default=None, help="输出 xlsx，默认 {round1_root}/round2_scores.xlsx")
    a = ap.parse_args()

    r1 = Path(a.round1_root)
    pred_xlsx = r1 / "cfd_predictions.xlsx"
    pics = r1 / "pred_pics"
    if not pred_xlsx.is_file():
        raise SystemExit(f"缺第一轮明细: {pred_xlsx}")
    if not pics.is_dir():
        raise SystemExit(f"缺 pred_pics（第一轮需带 --if_render）: {pics}")

    attrs = list(ALL_ATTRIBUTES) if a.attrs == "all" else [s.strip() for s in a.attrs.split(",")]
    sheets = pd.read_excel(pred_xlsx, sheet_name=None)
    df = pd.concat([d.assign(_nation=k) for k, d in sheets.items()], ignore_index=True)
    if a.limit:
        df = df.head(a.limit)
    print(f"[data] 第一轮样本 {len(df)}，属性 {len(attrs)}，图片目录 {pics}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, cfg = build_model(a, device)
    tf = T.Compose([T.Resize(tuple(cfg["FACE_INPUT_SIZE"])), T.ToTensor(),
                    T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])])

    rows = []
    for an in attrs:
        col_score = f"score_{an}"
        col_l = f"L*_{an}"
        if col_score not in df.columns or col_l not in df.columns:
            print(f"  [skip] {an}: 第一轮明细里没有 {col_score}/{col_l}")
            continue
        batch = []
        for _, r in df.iterrows():
            stem = str(r["图片名"])
            nation = str(r["_nation"])
            p = pics / f"{stem}_{an}.jpg"
            if not p.is_file():
                continue
            face_p = Path(str(r["face"]))
            if not face_p.is_file():
                face_p = resolve_image(Path(a.cfd_root) / str(r.get("cfd_nation", "")), stem + "-face") or face_p
            try:
                g = np.asarray(Image.open(p).convert("RGB"))
                f = np.asarray(Image.open(face_p).convert("RGB"))
            except Exception:
                continue
            ori = np.array([r["lab_point_L"], r["lab_point_a"], r["lab_point_b"]], dtype=np.float32)
            pred = np.array([r[col_l], r[f"a*_{an}"], r[f"b*_{an}"]], dtype=np.float32)
            if not (np.isfinite(ori).all() and np.isfinite(pred).all()):
                continue
            delta = pred - ori
            f2 = shift_lab(f, delta)
            batch.append((nation, stem, an, float(r[col_score]), f2, g, ori))
            if len(batch) >= a.batch_size:
                rows += _run(model, tf, device, batch)
                batch = []
        if batch:
            rows += _run(model, tf, device, batch)
        done = [x for x in rows if x["attribute"] == an]
        if done:
            s1 = np.mean([x["score_pass1"] for x in done])
            s2 = np.mean([x["score_pass2"] for x in done])
            up = np.mean([x["diff"] > 0 for x in done]) * 100
            print(f"  {an:18s} n={len(done):5d}  pass1={s1:.4f}  pass2={s2:.4f}  "
                  f"Δ={s2 - s1:+.4f}  上升比例={up:.1f}%")

    out = Path(a.out) if a.out else r1 / "round2_scores.xlsx"
    res = pd.DataFrame(rows)
    if res.empty:
        raise SystemExit("没有任何结果，检查 pred_pics 命名或第一轮明细")
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        for nation, sub in res.groupby("nation"):
            sub.drop(columns=["nation"]).to_excel(w, sheet_name=str(nation)[:31], index=False)
    print(f"\n[out] {out}  行数={len(res)}")
    print(f"[stat] 全属性平均 Δ={res['diff'].mean():+.4f}  上升比例={np.mean(res['diff'] > 0) * 100:.1f}%")

    # 把各属性均值也打出来，便于直接看结论
    print(res.groupby("attribute")[["score_pass1", "score_pass2", "diff"]].mean().round(4).to_string())


def _run(model, tf, device, batch):
    faces = torch.stack([tf(Image.fromarray(b[4])) for b in batch]).to(device)
    globs = torch.stack([tf(Image.fromarray(b[5])) for b in batch]).to(device)
    lps = torch.tensor(np.stack([b[6] for b in batch]), dtype=torch.float32, device=device)
    with torch.no_grad():
        out = model(faces, None, globs, stat_features=None, lab_point=lps)
    scores, _ = out if isinstance(out, tuple) else (out, None)
    probs = torch.sigmoid(scores).float().cpu().numpy()
    res = []
    for i, b in enumerate(batch):
        nation, stem, an, s1 = b[0], b[1], b[2], b[3]
        j = ALL_ATTRIBUTES.index(an)
        s2 = float(probs[i, j])
        res.append({"nation": nation, "图片名": stem, "attribute": an,
                    "score_pass1": s1, "score_pass2": s2, "diff": s2 - s1})
    return res


if __name__ == "__main__":
    main()
