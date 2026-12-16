"""F31 判别实验：backward 前先检查 isfinite，NaN/Inf loss 不得污染参数。

判据：
  1. 产出 inf 的 loss -> 参数完全不变（state_dict 全等）
  2. nonfinite_batches == 1
  3. 正常 loss -> 参数正常更新（对照组，证明检查没把正常训练也拦掉）
"""
import copy
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


def state_equal(a, b):
    return all(torch.equal(a[k], b[k]) for k in a)


class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = torch.nn.Linear(4, 1)

    def forward(self, x):
        return self.fc(x)


def run_once(bad: bool):
    """模拟 trainer 的一步：bad=True 时 loss 置为 inf。返回 (参数是否改变, 计数器)。"""
    torch.manual_seed(0)
    model = Tiny()
    opt = torch.optim.AdamW(model.parameters(), lr=1e-2)
    before = copy.deepcopy(model.state_dict())

    x = torch.randn(8, 4)
    y = torch.rand(8, 1)
    loss = torch.nn.functional.mse_loss(torch.sigmoid(model(x)), y)
    if bad:
        # 制造一个"会产出 inf"的 loss，同时保留计算图
        loss = loss * float("inf")

    nonfinite = 0
    # ==== 与 trainer.train_epoch 的 F31 顺序一致：先判，再 backward ====
    if not torch.isfinite(loss):
        nonfinite += 1
        opt.zero_grad(set_to_none=True)
    else:
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()

    after = model.state_dict()
    return state_equal(before, after), nonfinite


print("=" * 60)
print("F31")
print("=" * 60)

print("[1] inf loss -> 参数不得改变")
unchanged, cnt = run_once(bad=True)
check("params unchanged", unchanged, "" if unchanged else "params were modified!")
check("nonfinite_batches == 1", cnt == 1, f"got {cnt}")

print("[2] 正常 loss -> 参数必须更新（对照组）")
changed, cnt2 = run_once(bad=False)
check("params changed (control)", not changed, "" if not changed else "params unchanged?!")
check("nonfinite_batches == 0 (control)", cnt2 == 0, f"got {cnt2}")

print("[3] trainer 源码里 isfinite 检查必须在 backward 之前")
src = (Path(__file__).resolve().parents[1] / "trainer.py").read_text(encoding="utf-8")
i_isfinite = src.find("if not torch.isfinite(loss):")
i_backward = src.find("loss.backward()")
i_scale_back = src.find("self.scaler.scale(loss).backward()")
check("isfinite check exists", i_isfinite >= 0)
check("isfinite before loss.backward()", 0 <= i_isfinite < i_backward,
      f"isfinite@{i_isfinite} backward@{i_backward}")
check("isfinite before scaler.backward()", 0 <= i_isfinite < i_scale_back,
      f"isfinite@{i_isfinite} scaler@{i_scale_back}")
check("counter attribute declared", "self.nonfinite_batches = 0" in src)

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
sys.exit(0 if not FAIL else 1)
