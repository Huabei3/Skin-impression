"""B1 / B2 / B3 物理先验模块的独立判别实验。

注意：这些模块目前**不在** `icme/merge` 主干上（分支 feat/priors-b1b2b3），
      它们不会被正在跑的 `loso_v3_lossmask` / `loso_v3_delta_lab` 读到。

判据：
  B1 ColorAdapter
    - residual 初始化时恒等（输出 == 输入）
    - cat16 输出形状不变、值域在 [0,1]、无 NaN
    - 有可学习参数时能改变输出（梯度非零）
  B2 SkinMaskPooling
    - 全 1 mask 等价于 avg pool
    - mask 只保留部分区域时，池化结果 == 该区域的平均值
    - 空 mask 回退到 avg pool（fallback_to_avg=True）
    - 特征维度正确
  B3 IlluminantFiLM
    - cond=None 时恒等
    - 初始化时 γ=1, β=0 ⇒ 输出 == 输入
    - 有非零 cond 时输出改变
    - 梯度可回传
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.models.priors import ColorAdapter, SkinMaskPooling, IlluminantFiLM  # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


torch.manual_seed(0)

print("=" * 60)
print("B1 / B2 / B3 判别实验")
print("=" * 60)

# ============ B1 ColorAdapter ============
print("[B1] ColorAdapter")
x = torch.rand(4, 3, 16, 16)

# 1. residual init identity
ca = ColorAdapter(mode="residual", residual=True)
y = ca(x)
check("residual 初始恒等", torch.allclose(y, x), f"max|y-x|={float((y-x).abs().max()):.3e}")

# 2. cat16 shape/value range
ca16 = ColorAdapter(mode="cat16", residual=True)
y16 = ca16(x)
check("cat16 形状不变", y16.shape == x.shape)
check("cat16 值域 [0,1]", float(y16.min()) >= 0 and float(y16.max()) <= 1,
      f"range=[{float(y16.min()):.3f},{float(y16.max()):.3f}]")
check("cat16 无 NaN/Inf", bool(torch.isfinite(y16).all()))

# 3. learnable can change output
ca16.train()
opt = torch.optim.SGD(list(ca16.parameters()), lr=1e-2)
before = y16.detach().clone()
y16.sum().backward()
opt.step()
with torch.no_grad():
    after = ca16(x)
check("梯度可回传、参数可更新", float((after - before).abs().max()) > 0,
      f"Δmax={float((after-before).abs().max()):.3e}")

# 4. none mode identity
ca_none = ColorAdapter(mode="none")
check("mode=none 恒等", torch.allclose(ca_none(x), x))

# ============ B2 SkinMaskPooling ============
print("[B2] SkinMaskPooling")
feat = torch.rand(4, 8, 8, 8)
sm = SkinMaskPooling()

# 1. all-ones mask == avg pool
ones = torch.ones(4, 8, 8)
p1 = sm(feat, ones)
p_avg = feat.mean(dim=(2, 3))
check("全 1 mask == avg pool", torch.allclose(p1, p_avg, atol=1e-5),
      f"max|Δ|={float((p1-p_avg).abs().max()):.3e}")

# 2. mask 保留单像素 → 池化结果 == 该像素的特征
m = torch.zeros(4, 8, 8)
m[:, 0, 0] = 1.0
p2 = sm(feat, m)
v = feat[:, :, 0, 0]
check("单像素 mask 精确取该像素", torch.allclose(p2, v, atol=1e-5),
      f"max|Δ|={float((p2-v).abs().max()):.3e}")

# 3. 空 mask fallback
empty = torch.zeros(4, 8, 8)
p3 = sm(feat, empty)
check("空 mask 回退 avg pool", torch.allclose(p3, p_avg, atol=1e-5))

# 4. mask=None
p4 = sm(feat, None)
check("mask=None 回退 avg pool", torch.allclose(p4, p_avg, atol=1e-5))

# 5. shape
check("输出形状 (B,C)", p1.shape == (4, 8))

# 6. 上采样：mask 小尺寸自动 interpolate
m2 = torch.ones(4, 4, 4)
p5 = sm(feat, m2)
check("mask 尺寸不同自动上采样", torch.allclose(p5, p_avg, atol=1e-5),
      f"shape mask={tuple(m2.shape)}, feat={tuple(feat.shape)}")

# 7. 非全 1 mask：结果 == (F*M 求和)/M 总和
m3 = (torch.rand(4, 8, 8) > 0.5).float()
p6 = sm(feat, m3)
exp = (feat * m3.unsqueeze(1)).sum(dim=(2, 3)) / m3.sum(dim=(1, 2)).unsqueeze(1).clamp_min(1e-6)
check("加权池化 = 加权平均", torch.allclose(p6, exp, atol=1e-5))

# ============ B3 IlluminantFiLM ============
print("[B3] IlluminantFiLM")
fm = IlluminantFiLM(cond_dim=11, feat_dim=64)
f = torch.randn(4, 64)
c = torch.randn(4, 11)

# 1. cond=None identity
check("cond=None 恒等", torch.allclose(fm(f, None), f))

# 2. 初始化时 γ=1,β=0 ⇒ 输出 == 输入
check("初始化 γ=1,β=0 ⇒ 恒等", torch.allclose(fm(f, c), f, atol=1e-5),
      f"max|Δ|={float((fm(f,c)-f).abs().max()):.3e}")

# 3. 训练后（步）输出改变
fm.train()
opt = torch.optim.SGD(list(fm.parameters()), lr=1e-1)
fm(f, c).sum().backward()
opt.step()
check("更新后输出改变", not torch.allclose(fm(f, c), f, atol=1e-7))

# 4. 不同 cond 给出不同输出（调制是"按条件"的）
fm2 = IlluminantFiLM(cond_dim=11, feat_dim=64)
# 手动给它设置非平凡参数以检测条件依赖
with torch.no_grad():
    fm2.to_beta.weight.normal_(0, 0.1)
a = fm2(f, torch.zeros(4, 11))
b = fm2(f, torch.ones(4, 11) * 3)
check("不同 cond → 不同输出", not torch.allclose(a, b, atol=1e-7))

# 5. 维度检查
try:
    fm2(f, torch.randn(4, 5))
    check("cond 维度不匹配应报错", False)
except ValueError:
    check("cond 维度不匹配应报错", True)

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
if FAIL:
    for f in FAIL:
        print("  -", f)
sys.exit(0 if not FAIL else 1)
