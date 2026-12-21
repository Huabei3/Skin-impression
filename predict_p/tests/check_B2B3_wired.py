"""B2/B3 接入验证：默认关闭不变 + 打开时生效。

判据：
  A 默认（off）：illum_film 不建；forward 正常
  B B2 on：global_stream 用 skin_mask 加权池化，且全 1 mask == avg pool
  C B3 on：illum_film 存在且初始恒等（γ=1,β=0 ⇒ 输出==输入）
  D 两者都开：forward 正常
  E CLI：--skin-mask-pool / --illum-film 能解析并写入 config
"""
from __future__ import annotations
import sys
from pathlib import Path
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

from predict_p.config import Config
from predict_p.models.network import create_model


def _cfg(**kw):
    c = Config.get_config_dict()
    c["MODEL_VARIANT"] = "v3"
    c.update(kw)
    return c


def test_A_default_off():
    m = create_model(_cfg(), model_variant="v3")
    ok = (not hasattr(m, "illum_film")) and hasattr(m.global_stream, "_skin_pool")
    x = torch.randn(2, 3, 224, 224)
    out = m(x, None, x)
    return ok and out.shape == (2, 1), f"illum_film={hasattr(m,'illum_film')} out={tuple(out.shape)}"


def test_B_skin_mask_pool():
    # 必须在 eval 模式比较：training 模式 BN/Dropout 两次调用结果本来就会不同
    m = create_model(_cfg(PRIOR_SKIN_MASK_POOL=True), model_variant="v3").eval()
    x = torch.randn(2, 3, 224, 224)
    sm = torch.ones(2, 1, 224, 224)
    with torch.no_grad():
        out_masked = m(x, None, x, skin_mask=sm)
        out_plain = m(x, None, x, skin_mask=None)
    d = float((out_masked - out_plain).abs().max())
    ok = d < 1e-6
    return ok, f"全1mask==无mask: {ok} (max|Δ|={d:.2e})"


def test_C_illum_film_identity():
    m = create_model(_cfg(PRIOR_ILLUMINANT_FILM=True), model_variant="v3")
    ok = hasattr(m, "illum_film")
    fm = m.illum_film
    feat = torch.randn(2, 256)
    cond = torch.randn(2, 11)
    y = fm(feat, cond)
    same = torch.allclose(y, feat, atol=1e-6)
    return ok and same, f"illum_film={ok} 初始恒等={same}"


def test_D_both():
    m = create_model(_cfg(PRIOR_SKIN_MASK_POOL=True, PRIOR_ILLUMINANT_FILM=True), model_variant="v3")
    x = torch.randn(2, 3, 224, 224)
    sm = torch.zeros(2, 1, 224, 224); sm[:, :, 50:170, 50:170] = 1
    stat = torch.randn(2, 11)
    out = m(x, None, x, stat_features=stat, skin_mask=sm)
    return out.shape == (2, 1), f"out={tuple(out.shape)}"


def test_E_cli():
    import argparse
    from predict_p.b1_options import add_options, configure
    p = argparse.ArgumentParser()
    add_options(p)
    a = p.parse_args(["--skin-mask-pool", "--illum-film"])
    cfg = {"MODEL_VARIANT": "v3"}
    configure(a, cfg, training=True)
    ok = a.skin_mask_pool and a.illum_film and cfg.get("PRIOR_SKIN_MASK_POOL") and cfg.get("PRIOR_ILLUMINANT_FILM")
    return ok, f"cfg PRIOR_SKIN_MASK_POOL={cfg.get('PRIOR_SKIN_MASK_POOL')} IL={cfg.get('PRIOR_ILLUMINANT_FILM')}"


def test_F_b3_alone_uses_stat_and_grad():
    """审计 P1：B3 只开 --illum-film（不开 stat_stream）也要生效：
    stat_features 由 dataset 无条件构造（11 维），FiLM 的 gamma/beta 应收到梯度。"""
    m = create_model(_cfg(PRIOR_ILLUMINANT_FILM=True), model_variant="v3")
    assert hasattr(m, "illum_film")
    assert not bool(m.config.get("ABLATION_STAT_STREAM", False)), "B3 测试不该开 stat_stream"
    torch.manual_seed(0)
    feat = torch.randn(4, 256)
    cond = torch.randn(4, 11)
    # 零初始化（γ=1,β=0）下，第一步 to_gamma/to_beta 权重为 0 → 梯度为 0；
    # 走一步 SGD 后权重非零，第二步能看到 mlp 梯度非零。
    opt = torch.optim.SGD(m.illum_film.parameters(), lr=0.1)
    changed = False
    for _ in range(2):
        opt.zero_grad()
        y = m.illum_film(feat, cond)
        y.square().mean().backward()
        opt.step()
        changed = float((y - feat).abs().max()) > 1e-6
    g = m.illum_film.mlp[0].weight.grad
    grad_ok = g is not None and float(g.abs().max()) > 0
    return grad_ok and changed, f"B3 只开 illum-film: 输出改变={changed} 梯度非零={grad_ok}"


def main():
    res = []
    for name, fn in (("A 默认关闭", test_A_default_off),
                     ("B B2 skin mask", test_B_skin_mask_pool),
                     ("C B3 illum film", test_C_illum_film_identity),
                     ("D 两者同开", test_D_both),
                     ("E CLI 解析", test_E_cli),
                     ("F B3 单开(不依赖stat)", test_F_b3_alone_uses_stat_and_grad)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
