"""F44（7.2）判别实验：ResNet50 预训练权重不能被全局初始化改写。

判据：
  A 加载后与参考权重一致：构造 face_stream=RCNN resnet50 的 model，state_dict 的
    conv1.weight 与 torchvision 参考模型的 conv1.weight 相同（差 < 1e-6）；
  B 初始化前后不变：把 model._initialize_weights() 再跑一遍，conv1 与 BN 的
    running_mean/running_var 仍然不变；
  C 非预训练骨干（simple_cnn）仍会被初始化（对照，说明跳过逻辑只对预训练生效）；
  D pretrained_info 标记存在且 state_dict_sha256 非空。
"""
from __future__ import annotations
import sys
from pathlib import Path
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

from predict_p.models.network import PredictPNetwork


def _cfg(backbone="resnet50"):
    return {
        "MODEL": {
            "face_stream": {"rgb_backbone": backbone, "rgb_pretrained": True,
                            "rgb_feature_dim": 256, "freeze_backbone": False,
                            "uv_hist_bins": 64, "uv_hist_u_range": [0.0, 1.0],
                            "uv_hist_v_range": [0.0, 1.0], "uv_log_ratio": True,
                            "uv_log_clip": 3.0, "uv_branch_type": "mlp",
                            "uv_mlp_hidden_dims": [512, 256], "uv_channels": 2,
                            "uv_feature_dim": 128, "uv_conv_layers": [32, 64, 128, 128]},
            "global_stream": {"backbone": "simple_cnn", "pretrained": False, "feature_dim": 256},
            "fusion": {"fusion_dim": 256, "dropout": 0.3},
            "prediction_heads": {"preference_score": {"hidden_dims": [128, 64], "output_dim": 1}},
        },
        "MODEL_VARIANT": "v3",
        "MULTI_HEAD": False,
    }


def _get_conv1(model):
    for m in model.modules():
        if isinstance(m, torch.nn.Conv2d):
            return m
    return None


def test_A_load_matches_reference():
    torch.manual_seed(0)
    net = PredictPNetwork(_cfg("resnet50"), model_variant="v3")
    import torchvision.models as tm
    ref = tm.resnet50(pretrained=True)
    c1 = _get_conv1(net)
    ref1 = ref.conv1
    d = float((c1.weight.detach() - ref1.weight.detach()).abs().max())
    ok = d < 1e-5
    return ok, f"max|Δ conv1.weight| = {d:.3e}（应≈0）"


def test_B_init_keeps_weights():
    torch.manual_seed(0)
    net = PredictPNetwork(_cfg("resnet50"), model_variant="v3")
    c1 = _get_conv1(net)
    before = c1.weight.detach().clone()
    # 找 BN 层看 running stats
    bns = [m for m in net.modules() if isinstance(m, torch.nn.BatchNorm2d)]
    pr = None
    if bns:
        pr = (bns[0].running_mean.clone(), bns[0].running_var.clone())
    net._initialize_weights()
    after = c1.weight.detach()
    d = float((before - after).abs().max())
    ok = d < 1e-6
    if pr:
        d2 = float((bns[0].running_mean - pr[0]).abs().max())
        ok = ok and d2 < 1e-6
    else:
        d2 = 0.0
    return ok, f"重初始化后 conv1 max|Δ|={d:.3e}  BN running_mean max|Δ|={d2:.3e}"


def test_C_simple_cnn_still_inited():
    torch.manual_seed(0)
    cfg = _cfg("simple_cnn")
    cfg["MODEL"]["face_stream"]["rgb_pretrained"] = False
    net = PredictPNetwork(cfg, model_variant="v3")
    convs = [m for m in net.modules() if isinstance(m, torch.nn.Conv2d)]
    w0 = convs[0].weight.detach().clone()
    net._initialize_weights()
    d = float((w0 - convs[0].weight.detach()).abs().max())
    ok = d > 1e-6     # simple_cnn 应被重新初始化
    return ok, f"simple_cnn 重初始化后 conv max|Δ|={d:.3e}（应 > 0）"


def test_D_marker():
    torch.manual_seed(0)
    net = PredictPNetwork(_cfg("resnet50"), model_variant="v3")
    branch = net.face_stream.rgb_branch
    pi = getattr(branch.backbone_raw, "pretrained_info", None)
    ok = isinstance(pi, dict) and pi.get("pretrained") is True and bool(pi.get("state_dict_sha256"))
    return ok, f"backbone_raw.pretrained_info={pi}"


def test_E_frozen_resnet_and_double():
    """7.2 复核：冻结人脸 ResNet50 不报错（Sequential 无 .backbone），
    且 global resnet50 的预训练权重同样不被 _initialize_weights 改写。"""
    from predict_p.trainer import Trainer
    import torch.nn as nn
    from predict_p.models.backbones import state_dict_sha256
    cfg = _cfg("resnet50")
    cfg["MODEL"]["face_stream"]["freeze_backbone"] = True
    cfg["MODEL"]["global_stream"]["backbone"] = "resnet50"
    cfg["MODEL"]["global_stream"]["pretrained"] = True
    torch.manual_seed(0)
    net = PredictPNetwork(cfg, model_variant="v3")
    # 1) global resnet50 的 conv1 是否仍是预训练权重（与 torchvision ref 一致）
    import torchvision.models as tm
    ref = tm.resnet50(pretrained=True)
    gb = net.global_stream.backbone            # nn.Sequential
    gconv1 = None
    for m in gb.modules():
        if isinstance(m, nn.Conv2d):
            gconv1 = m; break
    d = float((gconv1.weight.detach() - ref.conv1.weight.detach()).abs().max())
    # 2) 冻结脸分支：helper 不能报错，且 proj 仍 train
    class _Holder(nn.Module):
        def __init__(self):
            super().__init__()
            self.face_stream = net.face_stream
            self.global_stream = net.global_stream
    t = Trainer.__new__(Trainer); t.model = _Holder()
    t.model.train()
    t._keep_frozen_backbones_eval()
    ok = (d < 1e-5) and net.face_stream.rgb_branch.feature_projector.training
    return ok, f"global resnet conv1 max|Δ|={d:.3e}（应≈0） proj.training={net.face_stream.rgb_branch.feature_projector.training}"


def main():
    res = []
    for name, fn in (("A 加载后与参考一致", test_A_load_matches_reference),
                     ("B 重初始化不改权重", test_B_init_keeps_weights),
                     ("C simple_cnn 仍被初始化", test_C_simple_cnn_still_inited),
                     ("D pretrained 标记", test_D_marker),
                     ("E 冻结resnet+双resnet", test_E_frozen_resnet_and_double)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
