"""F39 判别实验：patience 续训恢复 + TRAINING_DONE.json 三态判断。

判据：
  A. checkpoint 必须记录 patience_counter
  B. 续训时从 ckpt 恢复 patience_counter，而不是归零
  C. 训练结束写 TRAINING_DONE.json，字段齐全
  D. 旧 ckpt（无 patience_counter 字段）续训时给告警而不是静默归零
  E. runner 脚本用三态判断（DONE / ckpt / 无）而非「有 ckpt 就 SKIP」
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_dataset_importable  # noqa: E402

ensure_dataset_importable()

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))


print("=" * 60)
print("F39")
print("=" * 60)

src = (REPO / "predict_p" / "trainer.py").read_text(encoding="utf-8")

# ---- A. ckpt 记录 patience_counter ----
print("[A] checkpoint 记录 patience_counter")
# F40 起改为 getattr 容错（测试里构造的假 Trainer 可能没有该属性）
_N_PATIENCE_WRITE = src.count('"patience_counter": int(getattr(self, "patience_counter", 0))')
check("_save_best 写入 patience_counter",
      'ckpt = {' in src and _N_PATIENCE_WRITE >= 2,
      f"出现 {_N_PATIENCE_WRITE} 次（_save_best + _save_checkpoint 应为 2）")

# ---- B. 续训恢复而非归零 ----
print("[B] 续训恢复 patience_counter")
resume_block = src[src.index("def _resume_from_checkpoint"):src.index("def _maybe_normalize_target_score")]
check("读取 ckpt['patience_counter']", 'ckpt["patience_counter"]' in resume_block)
check("不再无条件置 0（旧写法 self.patience_counter = 0  # resume 时重置 patience 已移除）",
      "patience_counter = 0  # resume" not in src)
check("旧 ckpt 走告警分支", "F39] checkpoint 未记录 patience_counter" in src)

# ---- C. TRAINING_DONE.json ----
print("[C] 训练结束写 TRAINING_DONE.json")
check("_write_done_marker 存在", "def _write_done_marker" in src)
check("train() 结束时调用", "_write_done_marker(" in src.split("def _write_done_marker")[0])
for key in ["finished", "last_epoch", "num_epochs", "early_stopped", "patience",
            "best_val_r", "git_hash"]:
    check(f"payload 含 {key}", f'"{key}"' in src)

# ---- C2. 真实写一次，确认文件格式 ----
print("[C2] 实际写一次 DONE marker")
try:
    from predict_p.trainer import Trainer

    tmp = Path(tempfile.mkdtemp())
    (tmp / "results").mkdir(parents=True, exist_ok=True)

    fake = object.__new__(Trainer)
    fake.config = {"RESULT_DIR": str(tmp / "results")}
    fake.best_val_r = 0.9123
    fake.best_val_loss = 0.4567
    fake.patience_counter = 7
    fake.start_epoch = 51
    fake._fingerprint = lambda cfg: {"git_hash": "deadbeef"}

    Trainer._write_done_marker(fake, last_epoch=149, num_epochs=1000,
                               early_stopped=True, patience=100)
    p = tmp / "results" / "TRAINING_DONE.json"
    check("文件已生成", p.is_file())
    if p.is_file():
        d = json.loads(p.read_text(encoding="utf-8"))
        check("finished == True", d.get("finished") is True)
        check("last_epoch == 150（1-based）", d.get("last_epoch") == 150, str(d.get("last_epoch")))
        check("early_stopped == True", d.get("early_stopped") is True)
        check("best_val_r 正确", abs(d.get("best_val_r", 0) - 0.9123) < 1e-9)
        check("git_hash 记录", d.get("git_hash") == "deadbeef")
except Exception as e:  # noqa: BLE001
    check("DONE marker 写入", False, f"{type(e).__name__}: {e}")

# ---- E. runner 三态判断 ----
print("[E] runner 脚本三态判断")
for f in ["run_loso.sh", "run_loso_delta.sh"]:
    s = (REPO / f).read_text(encoding="utf-8")
    check(f"{f}: 检查 TRAINING_DONE.json", "results/TRAINING_DONE.json" in s)
    check(f"{f}: 有 DONE -> SKIP", re.search(r'if \[ -f "\$done_marker" \]', s) is not None)
    check(f"{f}: 有 ckpt 无 DONE -> RESUME 自身", 'resume_flag="--resume $ckpt"' in s)
    check(f"{f}: resume_flag 实际传入 python",
          "$resume_flag" in s.split("predict_p/train.py")[1] if "predict_p/train.py" in s else False)
    check(f"{f}: 已移除「有 ckpt 就 SKIP」的旧写法",
          'echo "SKIP $RACE $FM (ckpt exists)"' not in s)

print()
print(f"RESULT: {'PASS' if not FAIL else 'FAIL'}  ({len(OK)} ok, {len(FAIL)} failed)")
if FAIL:
    for f in FAIL:
        print("  -", f)
sys.exit(0 if not FAIL else 1)
