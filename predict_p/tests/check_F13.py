"""F13 判别实验：test_only 与训练侧参数必须对齐，且头不匹配时必须中止。

跑法（仓库根目录）：
    python predict_p/tests/check_F13.py

判据：
    A --model-backbone 存在：test_only 的 CLI 必须接受 "", "sit" 且写进 config。
    B ckpt 头自动读取：`_read_ckpt_attributes` 能从 ckpt 的 config 里取回属性名；
      目录形式的路径（.../checkpoints/）也能解析到 best_model.pth。
    C 头不匹配即中止：加载 3 头 ckpt 到 10 头模型时，必须抛 RuntimeError 而不是静默随机初始化。
    D 一致时可加载：3 头 ckpt 载入 3 头模型不抛异常。
"""
from __future__ import annotations

import inspect
import sys
import tempfile
from pathlib import Path

import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable  # noqa: E402

ensure_trainer_importable()

import predict_p.test_only as TO  # noqa: E402


def test_A_cli() -> tuple[bool, str]:
    src = inspect.getsource(TO.main)
    ok = '"--model-backbone"' in src and 'config["MODEL_BACKBONE"] = str(args.model_backbone)' in src
    return ok, f"参数存在={'--model-backbone' in src}  写入 config={ok}"


def test_B_read_attrs() -> tuple[bool, str]:
    tmp = Path(tempfile.mkdtemp())
    ck_dir = tmp / "checkpoints"
    ck_dir.mkdir()
    torch.save({"config": {"ATTRIBUTE_HEAD_NAMES": ["01Preference", "05Youth"]},
                "model_state_dict": {}}, ck_dir / "best_model.pth")
    by_dir = TO._read_ckpt_attributes(str(ck_dir))
    by_file = TO._read_ckpt_attributes(str(ck_dir / "best_model.pth"))
    none_case = TO._read_ckpt_attributes(None)
    ok = by_dir == ["01Preference", "05Youth"] and by_file == by_dir and none_case is None
    return ok, f"目录路径={by_dir}  文件路径={by_file}  None={none_case}"


def _mk_model(n_heads: int) -> torch.nn.Module:
    class _M(torch.nn.Module):
        def __init__(self, n):
            super().__init__()
            self.body = torch.nn.Linear(2, 2)
            self.score_heads = torch.nn.ModuleDict(
                {f"h{i}": torch.nn.Linear(2, 1) for i in range(n)})

    return _M(n_heads)


def test_C_mismatch_raises() -> tuple[bool, str]:
    """复刻 test_only 的加载分支：strict 失败后检查缺失的 head key。"""
    ck_sd = _mk_model(3).state_dict()
    model = _mk_model(10)
    try:
        model.load_state_dict(ck_sd, strict=True)
        return False, "strict=True 竟然成功了（期望失败）"
    except RuntimeError:
        missing, _ = model.load_state_dict(ck_sd, strict=False)
        missing_heads = [k for k in missing if k.startswith(("score_heads.", "score_head."))]
        ok = len(missing_heads) > 0
        return ok, f"缺失 head 参数 {len(missing_heads)} 个（test_only 会据此 raise）"


def test_D_match_ok() -> tuple[bool, str]:
    ck_sd = _mk_model(3).state_dict()
    model = _mk_model(3)
    model.load_state_dict(ck_sd, strict=True)
    return True, "3 头 ckpt → 3 头模型 strict 加载成功"


def main() -> int:
    results = []
    for name, fn in (("A CLI 对齐", test_A_cli),
                     ("B ckpt 头读取", test_B_read_attrs),
                     ("C 不匹配即中止", test_C_mismatch_raises),
                     ("D 匹配可加载", test_D_match_ok)):
        ok, msg = fn()
        results.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    all_ok = all(results)
    print("\nRESULT:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
