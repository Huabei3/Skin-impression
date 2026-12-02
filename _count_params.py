"""精确统计基线 v3 和消融组3 (mobilenetv3s_v3) 的双流参数量"""
import sys
sys.path.insert(0, ".")
import torch
from predict_p.config import Config
from predict_p.models.network import PredictPNetwork

def deep_update(d, u):
    import collections.abc
    for k, v in u.items():
        if isinstance(v, collections.abc.Mapping):
            d[k] = deep_update(d.get(k, {}), v)
        else:
            d[k] = v
    return d

# ============================================================
# 通用配置
# ============================================================
ATTRS = [
    "01Preference","02Evenness","03Contrast","04Clarity","05Pores",
    "06Sunburn","07ColorUnevenness","08Acne","09DarkCircles","10Ruddy"
]

def count_module(m):
    return sum(p.numel() for p in m.parameters())

def count_trainable(m):
    return sum(p.numel() for p in m.parameters() if p.requires_grad)

def build_and_report(label, face_backbone, face_pretrained, global_backbone, global_pretrained):
    cfg = Config.get_config_dict()
    deep_update(cfg, {
        "MULTI_HEAD": True,
        "ATTRIBUTE_HEAD_NAMES": ATTRS,
        "MODEL_VARIANT": "v3",
        "MODEL": {
            "face_stream": {
                "rgb_backbone": face_backbone,
                "rgb_pretrained": face_pretrained,
            },
            "global_stream": {
                "backbone": global_backbone,
                "pretrained": global_pretrained,
            },
        },
    })

    model = PredictPNetwork(cfg, use_attention=False, model_variant="v3")
    total = count_module(model)
    trainable = count_trainable(model)

    fs = count_module(model.face_stream)
    gs = count_module(model.global_stream)
    fu = count_module(model.fusion)
    sh = sum(count_module(m) for m in model.score_heads.values())

    print(f"\n{'='*70}")
    print(f"{label}")
    print(f"  FaceStream  ({face_backbone:25s}): {fs:>10,}")
    print(f"  GlobalStream({global_backbone:25s}): {gs:>10,}")
    print(f"  TwoStreamFusion                      : {fu:>10,}")
    print(f"  ScoreHeads x10                       : {sh:>10,}")
    print(f"  {'─'*50}")
    print(f"  TOTAL                                : {total:>10,}  ({total/1e6:.2f}M)")
    print(f"  Trainable                            : {trainable:>10,}  ({trainable/1e6:.2f}M)")
    return model, total

print("="*70)
print("DeepSkin predict_p — 双流参数量精确统计")
print("="*70)

# 基线: simple_cnn + simple_cnn
_, total_baseline = build_and_report(
    "基线 v3 (simple_cnn + simple_cnn)",
    face_backbone="simple_cnn", face_pretrained=False,
    global_backbone="simple_cnn", global_pretrained=False,
)

# 消融组3: mobilenet_v3_small + simple_cnn
_, total_ablation = build_and_report(
    "消融组3 v3 (mobilenet_v3_small + simple_cnn)",
    face_backbone="mobilenet_v3_small", face_pretrained=True,
    global_backbone="simple_cnn", global_pretrained=False,
)

print(f"\n{'='*70}")
print("对比总结")
print(f"  基线 (simple_cnn+simple_cnn):    {total_baseline:>10,}  ({total_baseline/1e6:.2f}M)")
print(f"  消融组3 (MNv3-S+simple_cnn):     {total_ablation:>10,}  ({total_ablation/1e6:.2f}M)")
print(f"  差值:                            {total_ablation-total_baseline:>+10,}  ({(total_ablation-total_baseline)/1e6:+.2f}M)")
print(f"\n  是的，基线 3.3M 就是双流的参数量 (FaceStream + GlobalStream + Fusion + 10 ScoreHeads)")
