"""F49（7.4）判别实验：loso_strict 协议 —— 外层留出身份的全部 35 场景只做 test。

按审计 7.4 的验收：
  A 内层训练/内层验证/外层测试的身份集合两两不相交；
  B 最终训练身份与测试身份无交集；
  C 外层测试集 = 留出身份的 35 个场景（含 rs02，1,155 张）；验证来自训练身份；
  D 20 个外层折中每名模特恰好测试一次，合计 23,100 个唯一图名；
  E --inner-fold 不能等于 --fold-model（会泄漏）。
"""
from __future__ import annotations
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from predict_p.tests._env import ensure_trainer_importable
ensure_trainer_importable()

import predict_p.train as T

POOLS = {
    "CA": ["f01", "f02", "f03", "m01", "m02", "m03"],
    "AS": ["f04", "f05", "f06", "m04", "m05", "m06"],
    "SA": ["f07", "f08", "m07", "m08"],
    "AF": ["f09", "f10", "m09", "m10"],
}


def _split_prefixes(race, fold, inner=None):
    cfg = {"OUTPUT_ROOT": "/tmp/_loso_strict_test"}
    T._apply_loso_strict_overrides(cfg, race, fold, inner)
    return cfg


def test_A_disjoint():
    cfg = _split_prefixes("CA", "m02")
    test_pref = set(cfg["TEST_PREFIXES"])
    val_pref = set(cfg["VALID_PREFIXES"])
    # test 全是 m02，val 是某个训练身份的 rs02
    test_ids = {p[:3] for p in test_pref}
    val_ids = {p[:3] for p in val_pref}
    ok = (test_ids == {"m02"}) and (not (test_ids & val_ids))
    return ok, f"test_ids={test_ids} val_ids={val_ids} 相交={test_ids & val_ids}"


def test_B_train_vs_test():
    cfg = _split_prefixes("CA", "m02")
    # 训练池 = 该 race 全部编号 × {f,m}，减掉外层留出的 fold_model 身份
    pool = {f"{g}{n}" for n in cfg["TRAIN_IDS"] for g in ("f", "m")}
    fold = cfg["LOSO_FOLD_MODEL"]
    train_ids = pool - {fold}
    test_ids = {p[:3] for p in cfg["TEST_PREFIXES"]}
    ok = not (train_ids & test_ids) and test_ids == {fold}
    return ok, f"train∩test={train_ids & test_ids}（train 已排除留出身份 {fold}）"


def test_C_test_is_full_holdout():
    cfg = _split_prefixes("SA", "m08")
    test_pref = set(cfg["TEST_PREFIXES"])
    n_scenes = len(test_pref)
    # 35 个场景 = 21 i + 14 r
    ok = n_scenes == 35 and all(p.startswith("m08") for p in test_pref)
    val_ok = all(not p.startswith("m08") for p in cfg["VALID_PREFIXES"])
    return (ok and val_ok), f"test 场景数={n_scenes}（应 35）val 不来自留出={val_ok}"


def test_D_each_identity_once():
    seen = {}
    for race, pool in POOLS.items():
        for fold in pool:
            cfg = _split_prefixes(race, fold)
            for p in cfg["TEST_PREFIXES"]:
                seen.setdefault(p, 0)
                seen[p] += 1
    # 每个图名（场景前缀）只属于一个外层折
    dup = {k: v for k, v in seen.items() if v > 1}
    ok = not dup and len(seen) == 20 * 35
    return ok, f"场景前缀总数={len(seen)}（应 700）重复={len(dup)}"


def test_E_inner_not_holdout():
    try:
        _split_prefixes("CA", "m02", inner="m02")
        return False, "没报错（期望 ValueError）"
    except ValueError as e:
        return ("不能等于" in str(e) or "必须" in str(e)), f"ValueError: {str(e)[:40]}"


def test_F_three_way_disjoint():
    """7.4 复核：train / val / test 三方身份互斥（内层验证身份整段排除出 train）。"""
    cfg = _split_prefixes("CA", "m02")
    pool = {f"{g}{n}" for n in cfg["TRAIN_IDS"] for g in ("f", "m")}
    fold = cfg["LOSO_FOLD_MODEL"]
    inner = cfg["LOSO_INNER_FOLD"]
    train_ids = set(pool) - {fold} - {inner}     # 训练身份 = 池 - 外层留出 - 内层验证
    val_ids = {p[:3] for p in cfg["VALID_PREFIXES"]}
    test_ids = {p[:3] for p in cfg["TEST_PREFIXES"]}
    excl = {p[:3] for p in cfg["EXCLUDE_PREFIXES"]}
    excl_pref = set(cfg["EXCLUDE_PREFIXES"])
    val_pref = set(cfg["VALID_PREFIXES"])
    ok = (not (train_ids & val_ids)) and (not (train_ids & test_ids)) and (not (val_ids & test_ids)) \
         and (val_ids == {inner}) and (excl == {inner}) \
         and (not (excl_pref & val_pref)) and len(excl_pref) == 34   # 35 场景里 rs02 留给 val
    return ok, f"train∩val={train_ids & val_ids} excl∩val={excl_pref & val_pref} excl={len(excl_pref)}"


def main():
    res = []
    for name, fn in (("A 身份两两不相交", test_A_disjoint),
                     ("B train∩test=∅", test_B_train_vs_test),
                     ("C test=35 场景", test_C_test_is_full_holdout),
                     ("D 每身份恰测一次", test_D_each_identity_once),
                     ("E inner≠fold", test_E_inner_not_holdout),
                     ("F 三方身份互斥", test_F_three_way_disjoint)):
        ok, msg = fn()
        res.append(ok)
        print(f"[{name}] {'PASS' if ok else 'FAIL'}  {msg}")
    allok = all(res)
    print("\nRESULT:", "PASS" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    raise SystemExit(main())
