"""
数据集类 - 处理人脸RGB图像、UV数据和Excel GT
"""
import os
import re
import hashlib
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from PIL import Image
import torchvision.transforms as transforms
import torchvision.transforms.functional as F
from pathlib import Path
from typing import Dict, Tuple, List, Optional
import logging
from sklearn.model_selection import train_test_split
import openpyxl

logger = logging.getLogger(__name__)


def read_required_mask(item, root):
    name = item["original_name"]
    path = item.get("mask_path")
    if not path:
        raise FileNotFoundError(f"B2 {name}: missing skin mask under {root}")
    try:
        with Image.open(path) as src:
            src.verify()
        with Image.open(path) as src:
            mask = src.convert("L")
    except Exception as exc:
        raise ValueError(f"B2 {name}: cannot decode mask {path}") from exc
    if mask.getbbox() is None:
        raise ValueError(f"B2 {name}: empty mask {path}")
    return mask


def check_transformed_mask(mask, item):
    # Three stride-2 stages of the formal global SimpleCNN followed by nearest pooling.
    size = tuple((v + 7) // 8 for v in mask.shape[-2:])
    small = torch.nn.functional.interpolate(mask.unsqueeze(0), size=size, mode="nearest")
    if mask.shape[0] != 1 or not torch.isfinite(mask).all() or small.sum() <= 1e-6:
        raise ValueError(f"B2 {item['original_name']}: empty transformed mask {item['mask_path']}")


def _resize_keep_aspect(img: "Image.Image", size) -> "Image.Image":
    """F07: 等比缩放到能放进 `size` 的最大尺寸，再用黑色居中填充到 `size`。

    旧实现 `F.resize(img, (224,224))` / `transforms.Resize((224,224))` 是**非等比**拉伸，
    4:3 / 16:9 的原图会被压扁，且 face 流与 global 流各按自己的比例变形（形变幅度不同），
    直接污染"肤色面积占比"这类与任务强相关的线索。

    P0 修正（审计 2026-12-21）：画布颜色必须按原图 mode 决定 —— 旧代码固定 `"RGB"`，
    灰度 mask（mode "L"）会被转成 3 通道，池化时 batch 维 256 vs 3 报错。
    """
    W, H = int(size[1]), int(size[0])          # PIL 用 (w, h)
    iw, ih = img.size
    mode = img.mode
    if iw <= 0 or ih <= 0:
        return Image.new(mode, (W, H), 0)
    scale = min(W / iw, H / ih)
    nw, nh = max(1, int(round(iw * scale))), max(1, int(round(ih * scale)))
    resample = Image.BICUBIC if mode in ("RGB", "L") else Image.NEAREST
    resized = img.resize((nw, nh), resample)
    if (nw, nh) == (W, H):
        return resized
    canvas = Image.new(mode, (W, H), 0)
    canvas.paste(resized, ((W - nw) // 2, (H - nh) // 2))
    return canvas


class ResizeKeepAspect:
    """F07: 可放进 transforms.Compose 的等比缩放 + 填充算子（保持与 Resize 相同的 size 语义）。"""

    def __init__(self, size):
        self.size = tuple(size) if isinstance(size, (tuple, list)) else (size, size)

    def __call__(self, img):
        return _resize_keep_aspect(img, self.size)

    def __repr__(self) -> str:  # pragma: no cover
        return f"ResizeKeepAspect(size={self.size})"


def config_mask_root_default() -> str:
    """F37: 场景级皮肤 mask 的默认根目录。

    优先级：环境变量 MASK_ROOT > 云端约定路径 /root/autodl-tmp/mask。
    该目录下每个 scene_person 一个子目录，内含 {scene}.JPG（rs01 / h3k ...）。
    本地没有该目录时，mask 列会退化为空，不影响训练。
    """
    env = os.environ.get("MASK_ROOT")
    if env:
        return env
    return "/root/autodl-tmp/mask"


def _infer_hflip_p(transform) -> float:
    """F15: 从 transform 里读出水平翻转概率；没有 RandomHorizontalFlip ⇒ 0.0。

    这样做让 `AUGMENTATION.horizontal_flip=False` 真正生效（旧实现无条件 p=0.5）。
    """
    if isinstance(transform, transforms.Compose):
        for t in transform.transforms:
            if isinstance(t, transforms.RandomHorizontalFlip):
                return float(t.p)
    return 0.0


class FacialPreferenceDataset(Dataset):
    """人脸颜色喜好度数据集"""
    
    def __init__(self, 
                 face_rgb_root: Path,
                 face_uv_root: Path,
                 gt_excel_path: Path,
                 split: str = 'train',
                 transform: Optional[transforms.Compose] = None,
                 seed: int = 42,
                 train_ratio: float = 0.7,
                 val_ratio: float = 0.15,
                 test_ratio: float = 0.15,
                 allowed_ids: Optional[List] = None,
                 global_rgb_root: Optional[Path] = None,
                 split_strategy: str = "stable_by_id_hash",
                 load_uv: bool = True,
                 uv_is_hist: bool = False,
                 uv_log_ratio: bool = False,
                 allowed_scenes: Optional[List] = None,
                 valid_prefixes: Optional[List[str]] = None,
                 test_prefixes: Optional[List[str]] = None,
                 exclude_prefixes: Optional[List[str]] = None,
                 split_export_path: Optional[str] = None,
                 lab_point_csv: Optional[str] = None,
                 attribute_gt_dir: Optional[str] = None,
                 attribute_names: Optional[List[str]] = None,
                 strict_split: bool = False,
                 nan_handling: str = "loss_mask",
                 image_resize_mode: str = "pad",
                 mask_root: Optional[str] = None, phase1=None,
                 _skin_mask_pool: bool = False, formal: bool = False):
        """
        初始化数据集
        
        Args:
            face_rgb_root: 人脸RGB图像根目录
            face_uv_root: 人脸UV数据根目录
            gt_excel_path: GT Excel文件路径
            split: 数据集划分 ('train', 'val', 'test')
            transform: 图像变换
            seed: 随机种子
            train_ratio: 训练集比例
            val_ratio: 验证集比例
            test_ratio: 测试集比例
            valid_prefixes: manual_prefix策略下进入valid的original_name前缀列表
            test_prefixes: manual_prefix策略下进入test的original_name前缀列表
            split_export_path: 划分结果导出xlsx路径（None不导出）
        """
        self.face_rgb_root = Path(face_rgb_root)
        self.face_uv_root = Path(face_uv_root)
        self.gt_excel_path = Path(gt_excel_path)
        self.split = split
        self.transform = transform
        self.phase1 = phase1
        self.seed = seed
        self.split_strategy = split_strategy
        self.strict_split = bool(strict_split)     # F03: True 时拒绝样本级划分
        # F28: 只保留论文 §5.2.1 定义的 loss_mask 语义。
        # skip_sample（丢整条样本）与 fallback_0.5（把 0.5 当标签）已删除。
        # 参数保留是为了兼容旧调用方传值，但只有 loss_mask 被接受。
        self.nan_handling = str(nan_handling or "loss_mask").strip().lower()
        if self.nan_handling != "loss_mask":
            raise ValueError(
                f"nan_handling={self.nan_handling!r} 已被移除（audit F28）。"
                "论文只定义逐头逐样本掩码，因此仅支持 'loss_mask'。"
            )
        # F07: "pad" 等比缩放+填充（默认）| "stretch" 旧的非等比拉伸
        self.resize_mode = str(image_resize_mode or "pad").strip().lower()
        if self.resize_mode not in {"pad", "stretch"}:
            raise ValueError(f"未知 image_resize_mode: {self.resize_mode}")
        # F37: 场景级皮肤 mask 根目录（{mask_root}/{scene_person}/{scene}.JPG）
        self.formal = formal
        self._mask_root = Path(mask_root or config_mask_root_default())
        self._skin_mask_pool = bool(_skin_mask_pool)  # B2: 由 create_data_loaders 经 **color 传入
        self.load_uv = bool(load_uv)
        self.uv_is_hist = bool(uv_is_hist)
        self.uv_log_ratio = bool(uv_log_ratio)
        self.valid_prefixes = self._normalize_prefixes(valid_prefixes)
        self.test_prefixes = self._normalize_prefixes(test_prefixes)
        self.exclude_prefixes = self._normalize_prefixes(exclude_prefixes) if exclude_prefixes else None
        self.split_export_path = split_export_path

        # ===== A13/A14/A15: fit_table.lab_values(i_point,:) 查表 =====
        self._lab_point = {}
        if lab_point_csv:
            import csv
            with open(lab_point_csv, newline="") as fh:
                for r in csv.DictReader(fh):
                    try:
                        self._lab_point[r["original_name"].strip()] = (
                            float(r["lab_L"]), float(r["lab_a"]), float(r["lab_b"]))
                    except (TypeError, ValueError):
                        self._lab_point[r["original_name"].strip()] = (np.nan,) * 3
            logger.info(f"Loaded lab_values(i_point,:) for {len(self._lab_point)} samples")
        # ==========================================

        # ===== A13 修正: 每属性各自的 lab_center / impression_index =====
        # 之前只从单一 toMax_gt.xlsx 取一份 L*a*b*，导致 10 个 head 共用同一目标。
        # 这里按属性读 toMax_gt_{attr}.xlsx，得到 name -> {attr: (L,a,b)} 与 {attr: score}。
        self._attr_names: List[str] = list(attribute_names or [])
        self._attr_lab: Dict[str, Dict[str, tuple]] = {}
        self._attr_score: Dict[str, Dict[str, float]] = {}
        if attribute_gt_dir and self._attr_names:
            _gt_dir = Path(attribute_gt_dir)
            for _attr in self._attr_names:
                _fp = _gt_dir / f"toMax_gt_{_attr}.xlsx"
                if not _fp.exists():
                    if self.formal:
                        raise FileNotFoundError(_fp)
                    logger.warning(f"[attr-gt] missing {_fp}")
                    continue
                _xls = pd.ExcelFile(_fp)
                for _sh in _xls.sheet_names:
                    if isinstance(allowed_scenes, list) and allowed_scenes and all(re.fullmatch(r"[fm]\d{2}[ir]", str(k)) for k in allowed_scenes) and _sh not in allowed_scenes:
                        continue
                    _df = pd.read_excel(_xls, sheet_name=_sh)
                    if _df.shape[1] < 5:
                        continue
                    for _row in _df.itertuples(index=False, name=None):
                        _name = str(_row[0]).strip()
                        try:
                            _sc = float(_row[1])
                            _lab = (float(_row[2]), float(_row[3]), float(_row[4]))
                        except (TypeError, ValueError):
                            continue
                        # 7.7: (50,0,0) 是缺失占位三元组 → 统一视为缺失（NaN），
                        #      与 test_only.load_per_attribute_gt 的规则一致；
                        #      否则多头训练会把占位当真实中心监督（审计 7.7：58,905 条）。
                        if (abs(_lab[0] - 50.0) < 0.01
                                and abs(_lab[1]) < 0.01 and abs(_lab[2]) < 0.01):
                            _lab = (float("nan"),) * 3
                        # 7.7 复核：07Fidelity 有 1,386 行「score 缺失 + L*=50 + a*/b* 与其他行相同」
                        #   （f04i/f06i/m06i 各 462 行）——L*=50 是占位，a*/b* 是复制值，
                        #   不是独立测量的中心。按「明确屏蔽规则」把这三条中心置 NaN。
                        elif (_attr == "07Fidelity" and not np.isfinite(_sc)
                              and abs(_lab[0] - 50.0) < 0.01):
                            _lab = (float("nan"),) * 3
                        self._attr_score.setdefault(_name, {})[_attr] = _sc
                        self._attr_lab.setdefault(_name, {})[_attr] = _lab
            logger.info(f"[attr-gt] loaded {len(self._attr_names)} attrs from {_gt_dir}, "
                        f"names={len(self._attr_score)}")
        # F08: 声明了多属性 head、却一个属性的 GT 都没读进来 ⇒ 立刻失败。
        self._guard_attribute_gt(attribute_gt_dir)
        # ==============================================================

        # 全局图根目录：默认回退到 face_rgb_root，便于兼容旧配置
        self.global_rgb_root = Path(global_rgb_root) if global_rgb_root is not None else self.face_rgb_root
        # 允许使用的编号（两位字符串，如 "01"），None 表示全部
        self.allowed_ids = self._normalize_ids(allowed_ids)
        self.allowed_scenes = self._normalize_scenes(allowed_scenes)
        self.allowed_scenes_set = set(self.allowed_scenes) if self.allowed_scenes is not None else None
        
        # 设置数据集划分比例
        self.train_ratio = train_ratio
        self.val_ratio = val_ratio
        self.test_ratio = test_ratio
        
        # 加载数据
        self.data_items = self._load_data()

        # Phase 0: 预计算 Statistical Stream 特征（scene_type, CCT, illuminance, ethnicity, gender）
        from predict_p.models.stat_stream import extract_metadata as _extract_stat
        for item in self.data_items:
            oname = item.get("original_name", "")
            item["stat_features"] = _extract_stat(oname) if oname else torch.zeros(11)

        # 如有需要，按编号过滤（基于子文件夹名/Sheet名，例如 f01i/m01r）
        if self.allowed_ids is not None:
            self._filter_by_ids()

        # 保存一份全量数据副本（供 manual_prefix 导出 xlsx 使用）
        self._all_data_items_for_export = list(self.data_items)

        # 数据集划分
        self._split_dataset_by_items()

        # F30: 统计本 split 内每个 head 的有效标注数，识别"永远不会被训练"的 head
        self._compute_head_coverage()

        logger.info(f"Loaded {len(self.data_items)} samples for {split} split")
        if self.untrained_heads:
            logger.warning(
                f"[dead-head] split={split} 以下 head 在本 split 内没有任何有效标签，"
                f"不会获得梯度、指标应记为 N/A: {self.untrained_heads}"
            )

    def _compute_head_coverage(self) -> None:
        """F30: 统计每个 attribute head 在当前 split 内的有效样本数。

        为什么需要：CA/SA/AF 从设计上就不采集 02Attractiveness / 04Cooperative，
        03Feminine 只在女性模特上有；这些 head 永远拿不到梯度，权重停在随机初始化，
        但 test() 仍会算出相关系数并当成模型能力汇报。
        这里把覆盖数记下来，供 trainer 与 test_only 把无效 head 标成 N/A。
        """
        names = list(getattr(self, "_attr_names", []) or [])
        self.head_coverage: Dict[str, int] = {a: 0 for a in names}
        if not names:
            self.untrained_heads: List[str] = []
            return

        for item in self.data_items:
            mask = item.get("attribute_mask")
            if mask is None:
                continue
            try:
                vals = np.asarray(mask).ravel()
            except Exception:  # noqa: BLE001
                continue
            for i, a in enumerate(names):
                if i < vals.size and float(vals[i]) > 0.5:
                    self.head_coverage[a] = self.head_coverage.get(a, 0) + 1

        self.untrained_heads = [a for a in names if self.head_coverage.get(a, 0) == 0]
        self.n_samples_this_split = len(self.data_items)
    
    def _export_data_check(self, data_items: List[Dict]) -> None:
        """把本次加载的全部样本导出成 data_check.xlsx（每个属性一个 sheet）。

        位置：与 split_result.xlsx 同级的 results/ 下，即
              {output_root}/{exp_name}/predict_p_{race}/results/data_check.xlsx
        每行 = 一张图；列 = data_item 各字段（路径、单目标 legacy、lab_point、
              该属性自己的 score 与 lab_center）+ mask 图片绝对路径。
        """
        import openpyxl

        out_path = Path(self.split_export_path).parent / "results" / "data_check.xlsx"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        attrs = list(self._attr_names) if self._attr_names else ["01Preference"]
        n_a = len(attrs)

        headers = ["original_name", "scene_person",
                   "face_rgb_path", "global_rgb_path", "mask_path",
                   "preference_score(legacy)", "preference_L(legacy)",
                   "preference_a(legacy)", "preference_b(legacy)",
                   "lab_point_L", "lab_point_a", "lab_point_b",
                   "score", "mask", "L*", "a*", "b*"]

        wb = openpyxl.Workbook(write_only=True)
        for ai, attr in enumerate(attrs):
            ws = wb.create_sheet(title=str(attr)[:31])
            ws.append(headers)
            for it in data_items:
                gp = Path(it.get("global_rgb_path") or "")
                fp = Path(it.get("face_rgb_path") or "")
                stem = str(it.get("original_name", "")).strip()
                scene_person = str(it.get("scene_person", "")).strip()
                # F37（2026-12-11）：mask 是「场景级」而不是「逐图」。
                # 实际位置：{mask_root}/{scene_person}/{scene}.JPG，其中 original_name = {scene}_{点号}
                # 旧实现只在 rendered_2max 里找 {name}-mask.png，导致该列整列 NaN。
                mask_p = ""
                # 场景名要从 original_name 里剥掉「模特编号 + i/r」前缀：
                #   m08rrs03_22 → rs03     f07il3k_22 → l3k
                # 磁盘文件名是 H3K.JPG / rs02.JPG（大写），所以还要做大小写回退。
                _scene = stem.rsplit("_", 1)[0] if "_" in stem else stem
                _scene = re.sub(r"^[fm]\d{2}[ir]", "", _scene) or _scene
                for _stem_cand in {_scene, _scene.upper(), _scene.lower()}:
                    for _ext in (".JPG", ".jpg", ".png", ".PNG"):
                        for _cand in (self._mask_root / scene_person / f"{_stem_cand}{_ext}",
                                      gp.parent / f"{_stem_cand}{_ext}"):
                            if _cand.is_file():
                                mask_p = str(_cand)
                                break
                        if mask_p:
                            break
                    if mask_p:
                        break
                if not mask_p:
                    for cand in (gp.parent / f"{stem}-mask.png", gp.parent / f"{stem}_mask.png",
                                 fp.parent / f"{stem}-mask.png"):
                        if cand.name and cand.is_file():
                            mask_p = str(cand)
                            break
                lp = it.get("lab_point") or (np.nan, np.nan, np.nan)
                pc = it.get("preference_center") or (np.nan, np.nan)
                sc = it.get("attribute_scores") or ()
                am = it.get("attribute_mask") or ()
                lab = it.get("attribute_lab") or ()
                ws.append([
                    stem, it.get("scene_person"),
                    it.get("face_rgb_path"), it.get("global_rgb_path"), mask_p,
                    it.get("preference_score"), it.get("preference_L"),
                    float(pc[0]) if len(pc) > 0 else np.nan,
                    float(pc[1]) if len(pc) > 1 else np.nan,
                    float(lp[0]), float(lp[1]), float(lp[2]),
                    float(sc[ai]) if ai < len(sc) else np.nan,
                    float(am[ai]) if ai < len(am) else np.nan,
                    float(lab[3 * ai]) if 3 * ai + 2 < len(lab) else np.nan,
                    float(lab[3 * ai + 1]) if 3 * ai + 2 < len(lab) else np.nan,
                    float(lab[3 * ai + 2]) if 3 * ai + 2 < len(lab) else np.nan,
                ])
        wb.save(out_path)
        logger.info(f"[data_check] exported {out_path}  rows={len(data_items)} sheets={n_a}")

    @staticmethod
    def _resolve_image_path(base: Path, stem: str) -> Path:
        """图像扩展名解析：.png 优先，其次 .jpg/.jpeg。

        都不存在时返回 .jpg 路径，交由调用方走原有的 "file not found" 分支，
        这样 toMax（只有 jpg）的行为与改动前完全一致。
        """
        for ext in (".png", ".jpg", ".jpeg"):
            p = base / f"{stem}{ext}"
            if p.exists():
                return p
        return base / f"{stem}.jpg"

    def _load_data(self) -> List[Dict]:
        """
        加载所有数据
        
        Returns:
            数据项列表，每项包含文件路径和标签
        """
        data_items = []
        n_skipped_attr = 0      # F09: nan_handling="skip_sample" 时被丢弃的样本数
        
        # 加载Excel文件
        excel_file = pd.ExcelFile(self.gt_excel_path)
        
        # 遍历每个sheet（每个sheet代表一个人在一个场景下的数据）
        for sheet_name in excel_file.sheet_names:
            if self.allowed_scenes_set is not None:
                if str(sheet_name).lower() not in self.allowed_scenes_set:
                    continue
            df = pd.read_excel(excel_file, sheet_name=sheet_name)
            
            # 获取场景和人物信息（从sheet名称解析）
            scene_person = sheet_name  # 例如: "person1_scene1"
            
            # 遍历每一行数据
            for idx, row in df.iterrows():
                # 获取原始文件名（第一列）
                original_name = row.iloc[0]
                
                # 获取喜好度评分（第二列）
                preference_score = float(row.iloc[1])

                # 获取喜好中心LAB（第3-5列）
                # 备注：模型目前只预测 a*/b*，但测试阶段的色差计算需要使用 GT 的 L*
                try:
                    l_star = float(row.iloc[2])
                except Exception:
                    l_star = np.nan
                a_star = float(row.iloc[3])
                b_star = float(row.iloc[4])

                # A9: (50, 0, 0) = placeholder missing Lab → NaN
                if abs(l_star - 50.0) < 0.01 and abs(a_star) < 0.01 and abs(b_star) < 0.01:
                    l_star = np.nan; a_star = np.nan; b_star = np.nan

                # 过滤无效标注（NaN/Inf）
                if not np.isfinite(preference_score):
                    continue
                if not np.isfinite(l_star):
                    l_star = np.nan  # keep sample, mask in loss
                if not np.isfinite(a_star) or not np.isfinite(b_star):
                    a_star = np.nan; b_star = np.nan  # keep sample, mask in loss
                
                # 构建文件路径
                # 人脸RGB文件：原名_face.png 优先，兼容 原名_face.jpg（PNG 无损，toMax 的历史数据仍是 jpg）
                face_rgb_path = self._resolve_image_path(self.face_rgb_root / scene_person,
                                                         f"{original_name}_face")

                # 全局RGB文件：原名.png 优先，兼容 原名.jpg（与人脸同一 original_name，不带 _face 后缀）
                global_rgb_path = self._resolve_image_path(self.global_rgb_root / scene_person,
                                                           original_name)
                
                # UV文件：原名_face_uv.npy
                face_uv_filename = f"{original_name}_face_uv.npy"
                face_uv_path = self.face_uv_root / scene_person / face_uv_filename
                
                # 检查文件是否存在（全局图若缺失，则回退到人脸RGB路径）
                if self.formal:
                    for image in (face_rgb_path, global_rgb_path):
                        if not image.is_file() or not image.stat().st_size:
                            raise FileNotFoundError(f"{original_name}: {image}")
                if not face_rgb_path.exists():
                    logger.warning(f"RGB file not found: {face_rgb_path}")
                    continue
                if self.load_uv and not face_uv_path.exists():
                    logger.warning(f"UV file not found: {face_uv_path}")
                    continue
                if not global_rgb_path.exists():
                    if getattr(self, 'phase1', None) is not None:
                        raise FileNotFoundError(global_rgb_path)
                    if getattr(self, '_skin_mask_pool', False):
                        # 审计 2026-12-21：global 图缺失却回落到 face 时，场景级 mask 的坐标会错配
                        # （mask 是场景图尺寸/位置，不是人脸图）→ 直接报错而不是静默混用
                        raise FileNotFoundError(
                            f"global_rgb 缺失但开启了 B2（skin_mask）：{global_rgb_path}；"
                            f"场景 mask 与 face 图坐标不对齐，拒绝回落")
                    logger.warning(f"Global RGB file not found: {global_rgb_path}, fallback to face_rgb_path")
                    global_rgb_path = face_rgb_path
                
                # F09: 属性 target 由 nan_handling 决定（loss_mask 填 0.0 / fallback_0.5 填 0.5 /
                #      skip_sample 直接丢样本）。NaN 不会进 BCE，权重不会被污染。
                if self._attr_names:
                    _scores, _mask, _skip = self._build_attr_targets(original_name)
                    if _skip:
                        n_skipped_attr += 1
                        continue
                else:
                    _scores, _mask = (), ()

                # 添加数据项
                data_item = {
                    'face_rgb_path': str(face_rgb_path),
                    'face_uv_path': str(face_uv_path),
                    'global_rgb_path': str(global_rgb_path),
                    'preference_score': preference_score,
                    'preference_L': float(l_star),
                    'preference_center': (a_star, b_star),
                    'lab_point': self._lab_point.get(str(original_name).strip(),
                                 (np.nan, np.nan, np.nan)),   # A13/A14/A15
                    'attribute_scores': _scores,
                    'attribute_mask': _mask,
                    'attribute_lab': tuple(
                        _v for _a in self._attr_names
                        for _v in self._attr_lab.get(str(original_name).strip(), {}).get(_a, (np.nan,) * 3)
                    ) if self._attr_names else (),   # A13 修正: 每属性 lab_center
                    'scene_person': scene_person,
                    'original_name': original_name
                }
                # B2: 把场景级 mask 的路径存进 data_item（供 __getitem__ 加载）
                _mask_p = ""
                if getattr(self, "_skin_mask_pool", False):
                    _scene = original_name.rsplit("_", 1)[0] if "_" in original_name else original_name
                    _scene = re.sub(r"^[fm]\d{2}[ir]", "", _scene) or _scene
                    for _stem_cand in dict.fromkeys((_scene, _scene.upper(), _scene.lower())):
                        for _ext in (".JPG", ".jpg", ".png", ".PNG"):
                            for _cand in (self._mask_root / scene_person / f"{_stem_cand}{_ext}",):
                                if _cand.is_file():
                                    _mask_p = str(_cand)
                                    break
                            if _mask_p:
                                break
                        if _mask_p:
                            break
                    if _mask_p:
                        data_item["mask_path"] = _mask_p
                data_items.append(data_item)
        
        # 数据体检表（只在 train 数据集导出一次，与 split_result.xlsx 同目录）
        if self.split_export_path:
            try:
                self._export_data_check(data_items)
            except Exception as _e:
                logger.warning(f"[data_check] export failed: {_e}")

        logger.info(f"Total loaded samples: {len(data_items)}"
                    + (f"（F28: 丢弃 {n_skipped_attr} 条，loss_mask 下应为 0）"
                       if n_skipped_attr else ""))
        return data_items

    @staticmethod
    def _normalize_ids(allowed_ids: Optional[List]) -> Optional[List[str]]:
        """将编号标准化为两位字符串列表；None 或 'all' 返回 None。

        支持输入：
        - None / 'all'：返回 None（表示使用全部）
        - ["01", "02"] 或 [1, 2]：返回 ["01", "02"]
        """
        if allowed_ids is None:
            return None
        if isinstance(allowed_ids, str):
            if allowed_ids.lower() == 'all':
                return None
            # 逗号分隔字符串也支持，例如 "01,02,03"
            parts = [p.strip() for p in allowed_ids.split(',') if p.strip()]
            return [f"{int(p):02d}" for p in parts if p.isdigit() or p.isnumeric()]
        norm: List[str] = []
        for x in allowed_ids:
            try:
                norm.append(f"{int(x):02d}")
            except Exception:
                # 忽略非数字项
                continue
        return norm if norm else None

    @staticmethod
    def _normalize_scenes(allowed_scenes: Optional[List]) -> Optional[List[str]]:
        """
        Normalize scene/sheet selection.

        Supported:
          - None / "all": return None
          - "inLab,outdoor": return ["inlab", "outdoor"]
          - ["inLab", "outdoor"]: return ["inlab", "outdoor"]
        """
        if allowed_scenes is None:
            return None
        if isinstance(allowed_scenes, str):
            s = allowed_scenes.strip()
            if not s or s.lower() == "all":
                return None
            parts = [p.strip() for p in s.split(",") if p.strip()]
            return sorted({p.lower() for p in parts}) if parts else None
        parts = []
        for x in allowed_scenes:
            sx = str(x).strip()
            if sx:
                parts.append(sx.lower())
        return sorted(set(parts)) if parts else None

    def _build_attr_targets(self, original_name: str):
        """按论文 §5.2.1 的 loss_mask 语义生成 (scores, mask, skip)。

        论文只定义了一种方式：逐头逐样本二值掩码，缺失处 target 填 0.0、mask 填 0.0，
        该位置对 loss 与梯度贡献为 0；样本本身永远保留。

        F28：删除 nan_handling 的 skip_sample / fallback_0.5 两个分支。
        理由：skip_sample 会丢掉任一属性缺失的整条样本（本数据集 CA/SA/AF 缺 02/04，
        丢样本率 76%）；fallback_0.5 会把 0.5 当真实标签学习。两者都与论文不符。
        返回值第三位 skip 恒为 False，保留是为了不改动调用方的解包。

        F36（2026-12-11）：缺失处 target 由 0.0 改为 NaN。
        0.0 是「假标签占位」——只要 loss 里任何一处忘了乘 mask，16170 行 02Attractiveness
        就会变成"这个肤色吸引力为 0"的真实标签，且完全静默。改成 NaN 后，遗漏 mask 会在
        BCEWithLogits 里立刻报错，而不是静默学错。
        loss 侧仍以 mask 为准（NaN 不参与梯度），二者语义一致。
        """
        name = str(original_name).strip()
        per_name = self._attr_score.get(name, {})
        raw = [per_name.get(a, float("nan")) for a in self._attr_names]
        have = [bool(np.isfinite(v)) for v in raw]
        return (tuple(float(v) if ok else float("nan") for v, ok in zip(raw, have)),
                tuple(1.0 if ok else 0.0 for ok in have),
                False)

    def _guard_attribute_gt(self, attribute_gt_dir) -> None:
        """F08: 多属性头却没有任何属性 GT 时直接中止。

        旧行为是静默退化：`__getitem__` 不产出 attribute_scores ⇒ trainer 退回
        preference_score ⇒ loss 的 expand 兜底让 10 个 head 学同一个标签（S1 的复活路径）。
        """
        if not self._attr_names or self._attr_score:
            return
        why = ("attribute_gt_dir 为空" if not attribute_gt_dir
               else f"{Path(attribute_gt_dir)} 下没有可读的 toMax_gt_*.xlsx")
        raise RuntimeError(
            f"[attr-gt] 声明了 {len(self._attr_names)} 个属性 head"
            f"（{','.join(self._attr_names[:3])}…），但没加载到任何属性 GT（{why}）。"
            "继续训练会让所有 head 学同一个标签，已中止；"
            "若确实只训单目标，请去掉 --multi-head / --attributes。"
        )

    @staticmethod
    def _load_npy_fix(path: str) -> np.ndarray:
        """鲁棒加载 .npy 文件，兼容文件头被错误 UTF-8 编码（开头多 0xc2 字节）的情况。

        正常 .npy 文件头: \\x93NUMPY
        损坏 .npy 文件头: \\xc2\\x93NUMPY  (0x93 被错误编码为 UTF-8 双字节)
        """
        with open(path, 'rb') as f:
            header = f.read(6)
            if header == b'\x93NUMPY':
                # 正常文件：seek 回开头，交给 numpy
                f.seek(0)
                return np.load(f, allow_pickle=True)
            elif header == b'\xc2\x93NUMP':
                # 损坏文件：跳过第一个字节，从第二个字节开始读
                f.seek(1)
                return np.load(f, allow_pickle=True)
            else:
                # 未知格式，回退到标准加载
                f.seek(0)
                return np.load(f, allow_pickle=True)

    @staticmethod
    def _normalize_prefixes(prefixes: Optional[List[str]]) -> Optional[set]:
        """标准化前缀列表：None/空列表 → None，否则返回 set"""
        if prefixes is None:
            return None
        if isinstance(prefixes, (list, tuple, set)):
            cleaned = {str(p).strip() for p in prefixes if p and str(p).strip()}
            return cleaned if cleaned else None
        return None

    @staticmethod
    def _extract_prefix_from_original_name(original_name: str) -> str:
        """从 original_name 提取场景前缀（去掉末尾 _数字 后缀）。
        
        例如: "f08rrs02_01" → "f08rrs02"
              "f05ih3k_15" → "f05ih3k"
              "no_underscore" → "no_underscore" (不变)
        """
        s = str(original_name)
        parts = s.rsplit("_", 1)
        if len(parts) == 2 and parts[1].isdigit():
            return parts[0]
        return s

    @staticmethod
    def _extract_id_from_name(name: str) -> Optional[str]:
        r"""从子文件夹/Sheet 名（如 f01i/m01r）中提取两位编号。

        规则：匹配 ^[fm](\d{2})[ir]$，匹配成功返回两位数字，否则返回 None。
        """
        m = re.match(r'^[fm](\d{2})[ir]$', name)
        if m:
            return m.group(1)
        return None

    def _filter_by_ids(self) -> None:
        """按编号过滤数据项。"""
        before = len(self.data_items)
        filtered: List[Dict] = []
        for item in self.data_items:
            sid = self._extract_id_from_name(item['scene_person'])
            if sid is None:
                # 不符合命名规则的 sheet/文件夹，直接跳过（严格遵循用户的命名约定）
                continue
            if sid in self.allowed_ids:
                filtered.append(item)
        self.data_items = filtered
        logger.info(f"Filtered by IDs {self.allowed_ids}: {before} -> {len(self.data_items)} samples")
    
    def _split_dataset(self):
        """
        根据seed进行3-fold数据集划分
        """
        # 获取所有场景-人物组合
        scene_persons = list(set([item['scene_person'] for item in self.data_items]))
        
        # 设置随机种子以确保可重复性
        np.random.seed(self.seed)
        np.random.shuffle(scene_persons)
        
        # 计算划分点
        n_total = len(scene_persons)
        # 先确定训练集场景数
        n_train = max(1, int(round(n_total * self.train_ratio))) if n_total > 0 else 0
        n_train = min(n_train, n_total)
        # 对剩余场景，按 val:test 比例切分，避免 test 为 0
        rem = max(0, n_total - n_train)
        if rem == 0:
            n_val = 0
            n_test = 0
        else:
            vt = max(1e-6, float(self.val_ratio) + float(self.test_ratio))
            n_val = int(round(rem * (float(self.val_ratio) / vt)))
            if rem >= 2:
                n_val = max(1, min(rem - 1, n_val))
            else:
                n_val = 0
            n_test = rem - n_val

        # 划分场景-人物组合
        train_scenes = scene_persons[:n_train]
        vt_scenes = scene_persons[n_train:]
        val_scenes = vt_scenes[:n_val]
        test_scenes = vt_scenes[n_val:]
        
        # 根据split筛选数据
        if self.split == 'train':
            self.data_items = [item for item in self.data_items 
                              if item['scene_person'] in train_scenes]
        elif self.split == 'val':
            self.data_items = [item for item in self.data_items 
                              if item['scene_person'] in val_scenes]
        elif self.split == 'test':
            self.data_items = [item for item in self.data_items 
                              if item['scene_person'] in test_scenes]
        else:
            raise ValueError(f"Invalid split: {self.split}")
    
    def _split_dataset_by_items_legacy_shuffle(self) -> None:
        """旧版样本级划分：对当前 data_items 直接洗牌后切 train/val/test。

        注意：该策略对“先过滤 allowed_ids 再切分”的场景不稳定，
        不同编号组合会改变每个编号内部的 train/val/test 归属。
        仅用于兼容历史训练的 checkpoint（不想重训但想复现当时的划分）。
        """
        n_total = len(self.data_items)
        if n_total == 0:
            return
        indices = np.arange(n_total)
        np.random.seed(self.seed)
        np.random.shuffle(indices)

        n_val = int(round(n_total * float(self.val_ratio)))
        n_test = int(round(n_total * float(self.test_ratio)))
        n_train = n_total - n_val - n_test

        # 确保在样本允许的前提下，val/test 非空
        if n_total >= 2:
            if self.val_ratio > 0 and n_val == 0:
                if n_train > 1:
                    n_train -= 1
                    n_val += 1
                elif n_test > 0:
                    n_test -= 1
                    n_val += 1
            if self.test_ratio > 0 and n_test == 0:
                if n_train > 1:
                    n_train -= 1
                    n_test += 1
                elif n_val > 1:
                    n_val -= 1
                    n_test += 1

        train_idx = indices[:n_train]
        val_idx = indices[n_train:n_train + n_val]
        test_idx = indices[n_train + n_val:]

        if self.split == 'train':
            self.data_items = [self.data_items[i] for i in train_idx]
        elif self.split == 'val':
            self.data_items = [self.data_items[i] for i in val_idx]
        elif self.split == 'test':
            self.data_items = [self.data_items[i] for i in test_idx]
        else:
            raise ValueError(f"Invalid split: {self.split}")

    def _split_dataset_by_items_stable_by_id_hash(self) -> None:
        """样本级划分（稳定且可复现），按编号分组后切分 train/val/test。

        设计目标：
        - 固定 seed 后，同一个样本永远分到同一个 split；
        - 当 allowed_ids 改变（选择 01/02/任意组合）时，每个编号内部的划分保持不变；
        - 允许 TRAIN_IDS 与 TEST_IDS 交叠时，也能保证 train/val/test 互斥，避免“训练见过测试样本”。
        """
        n_total = len(self.data_items)
        if n_total == 0:
            return

        def _stable_int(text: str) -> int:
            # 使用稳定哈希，避免 Python 内置 hash 的随机化导致跨进程/跨运行不一致
            h = hashlib.md5(text.encode("utf-8")).digest()
            return int.from_bytes(h[:8], byteorder="big", signed=False)

        def _split_counts(n: int) -> tuple[int, int, int]:
            n_val = int(round(n * float(self.val_ratio)))
            n_test = int(round(n * float(self.test_ratio)))
            n_train = n - n_val - n_test

            # 确保在样本允许的前提下，val/test 非空
            if n >= 2:
                if self.val_ratio > 0 and n_val == 0:
                    if n_train > 1:
                        n_train -= 1
                        n_val += 1
                    elif n_test > 0:
                        n_test -= 1
                        n_val += 1
                if self.test_ratio > 0 and n_test == 0:
                    if n_train > 1:
                        n_train -= 1
                        n_test += 1
                    elif n_val > 1:
                        n_val -= 1
                        n_test += 1

            # 兜底：避免出现负数（极端比例设置/浮点误差）
            if n_train < 0:
                n_train = 0
            if n_val < 0:
                n_val = 0
            if n_test < 0:
                n_test = 0
            # 再兜底：保证总和为 n（必要时从 n_train 调整）
            s = n_train + n_val + n_test
            if s != n:
                n_train = max(0, n_train + (n - s))
            return n_train, n_val, n_test

        # 1) 按编号分组（编号从 scene_person 中提取，如 f01i/m01r -> "01"）
        groups: Dict[str, List[int]] = {}
        for idx, item in enumerate(self.data_items):
            sid = self._extract_id_from_name(item.get("scene_person", ""))
            group_key = sid if sid is not None else str(item.get("scene_person", "unknown"))
            groups.setdefault(group_key, []).append(idx)

        # 2) 每组内使用“样本稳定哈希”排序，再按比例切分
        train_idx: List[int] = []
        val_idx: List[int] = []
        test_idx: List[int] = []

        for group_key in sorted(groups.keys()):
            g_indices = groups[group_key]
            g_indices_sorted = sorted(
                g_indices,
                key=lambda i: _stable_int(
                    f"{int(self.seed)}|{self.data_items[i].get('scene_person','')}|{self.data_items[i].get('original_name','')}"
                ),
            )

            n_train, n_val, n_test = _split_counts(len(g_indices_sorted))
            train_idx.extend(g_indices_sorted[:n_train])
            val_idx.extend(g_indices_sorted[n_train:n_train + n_val])
            test_idx.extend(g_indices_sorted[n_train + n_val:n_train + n_val + n_test])

        # 3) 选择 split 对应的子集
        if self.split == 'train':
            chosen = train_idx
        elif self.split == 'val':
            chosen = val_idx
        elif self.split == 'test':
            chosen = test_idx
        else:
            raise ValueError(f"Invalid split: {self.split}")

        self.data_items = [self.data_items[i] for i in chosen]

    @staticmethod
    def _extract_group_prefix_from_original_name(original_name: str) -> Optional[str]:
        """
        提取“同源样本组”前缀，用于避免将强相关样本拆到不同 split 造成泄漏。

        典型场景（OPPO 实验数据）:
          original_name = "cropped_inLab01_01" ... "cropped_inLab01_49"
        这些样本通常共享同一底图，仅皮肤色不同，应当作为一个 group 一起切分。

        规则（尽量保守）:
          - 若存在 '_' 且最后一段为纯数字（如 "01" / "49"），则返回去掉最后一段后的前缀；
          - 否则返回 None。
        """
        if not original_name:
            return None
        parts = str(original_name).split("_")
        if len(parts) < 2:
            return None
        last = parts[-1]
        if not last.isdigit():
            return None
        prefix = "_".join(parts[:-1]).strip()
        return prefix or None

    def _split_dataset_by_items_stable_by_original_prefix(self) -> None:
        """
        样本组级别的稳定切分（避免强相关样本跨 split）。

        与 stable_by_id_hash 的差异:
          - stable_by_id_hash 是“组内按样本切分”，适用于每个样本相对独立的情况；
          - 本策略是“组作为整体切分”，适用于同一个 original_name 前缀代表同一底图/同一人
            的多种变体（如 OPPO 的 49 张皮肤色版本），否则会导致 test 过于乐观。
        """
        n_total = len(self.data_items)
        if n_total == 0:
            return

        def _stable_int(text: str) -> int:
            h = hashlib.md5(text.encode("utf-8")).digest()
            return int.from_bytes(h[:8], byteorder="big", signed=False)

        def _split_counts(n: int) -> tuple[int, int, int]:
            n_val = int(round(n * float(self.val_ratio)))
            n_test = int(round(n * float(self.test_ratio)))
            n_train = n - n_val - n_test

            if n >= 2:
                if self.val_ratio > 0 and n_val == 0:
                    if n_train > 1:
                        n_train -= 1
                        n_val += 1
                    elif n_test > 0:
                        n_test -= 1
                        n_val += 1
                if self.test_ratio > 0 and n_test == 0:
                    if n_train > 1:
                        n_train -= 1
                        n_test += 1
                    elif n_val > 1:
                        n_val -= 1
                        n_test += 1

            if n_train < 0:
                n_train = 0
            if n_val < 0:
                n_val = 0
            if n_test < 0:
                n_test = 0
            s = n_train + n_val + n_test
            if s != n:
                n_train = max(0, n_train + (n - s))
            return n_train, n_val, n_test

        # 1) 构建样本组
        groups: Dict[str, List[int]] = {}
        for idx, item in enumerate(self.data_items):
            scene_person = str(item.get("scene_person", ""))
            original_name = str(item.get("original_name", ""))
            group_prefix = self._extract_group_prefix_from_original_name(original_name)
            if group_prefix is not None:
                group_key = f"{scene_person}|{group_prefix}"
            else:
                # 回退：优先按两位编号（旧规则），否则按 sheet/folder 名
                sid = self._extract_id_from_name(scene_person)
                group_key = sid if sid is not None else scene_person
            groups.setdefault(group_key, []).append(idx)

        group_keys_sorted = sorted(
            groups.keys(),
            key=lambda k: _stable_int(f"{int(self.seed)}|{k}"),
        )

        n_train_g, n_val_g, n_test_g = _split_counts(len(group_keys_sorted))
        train_groups = set(group_keys_sorted[:n_train_g])
        val_groups = set(group_keys_sorted[n_train_g:n_train_g + n_val_g])
        test_groups = set(group_keys_sorted[n_train_g + n_val_g:n_train_g + n_val_g + n_test_g])

        train_idx: List[int] = []
        val_idx: List[int] = []
        test_idx: List[int] = []
        for gk in group_keys_sorted:
            if gk in train_groups:
                train_idx.extend(groups[gk])
            elif gk in val_groups:
                val_idx.extend(groups[gk])
            else:
                test_idx.extend(groups[gk])

        if self.split == "train":
            chosen = train_idx
        elif self.split == "val":
            chosen = val_idx
        elif self.split == "test":
            chosen = test_idx
        else:
            raise ValueError(f"Invalid split: {self.split}")

        self.data_items = [self.data_items[i] for i in chosen]

    def _split_dataset_by_items(self) -> None:
        """按 split_strategy 选择切分实现。"""
        strategy_raw = (getattr(self, "split_strategy", None) or "stable_by_id_hash").strip().lower()
        if strategy_raw in {"stable", "stable_by_id", "stable_by_id_hash", "by_id", "hash"}:
            # F03: 该策略是"样本级"划分 —— 同一受试者的图会同时出现在 train/test。
            # 默认只告警；配置 STRICT_SPLIT=True 时直接拒绝，避免静默泄漏。
            msg = ("split_strategy=stable_by_id_hash 是【样本级】划分：同一受试者的图像会同时出现在 "
                   "train/val/test（身份泄漏）。论文口径的受试者级划分请用 --race（manual_prefix）。")
            if bool(getattr(self, "strict_split", False)):
                raise ValueError(msg + " [STRICT_SPLIT=True，已中止]")
            logger.warning(msg)
            return self._split_dataset_by_items_stable_by_id_hash()
        if strategy_raw in {"stable_by_original_prefix", "stable_by_prefix", "stable_by_group", "group"}:
            return self._split_dataset_by_items_stable_by_original_prefix()
        if strategy_raw in {"legacy", "legacy_shuffle", "shuffle"}:
            return self._split_dataset_by_items_legacy_shuffle()
        if strategy_raw in {"manual_prefix", "manual"}:
            return self._split_dataset_by_items_manual_prefix()
        raise ValueError(f"Unknown split_strategy: {self.split_strategy}")

    def _split_dataset_by_items_manual_prefix(self) -> None:
        """手动前缀划分策略。
        
        根据 VALID_PREFIXES / TEST_PREFIXES 配置，将匹配前缀的样本分配到 valid/test，
        其余全进 train。前缀从 original_name 提取（去掉末尾 _数字）。
        
        导出 xlsx 到 SPLIT_EXPORT_PATH（如果配置了）。
        """
        valid_prefixes: Optional[set] = getattr(self, "valid_prefixes", None)
        test_prefixes: Optional[set] = getattr(self, "test_prefixes", None)
        exclude_prefixes: Optional[set] = getattr(self, "exclude_prefixes", None)
        export_path: Optional[set] = getattr(self, "split_export_path", None)
        
        # 如果没配手动前缀，回退到 stable_by_id_hash
        if not valid_prefixes and not test_prefixes:
            logger.info("manual_prefix: no VALID_PREFIXES/TEST_PREFIXES configured, falling back to stable_by_id_hash")
            return self._split_dataset_by_items_stable_by_id_hash()
        
        n_total = len(self.data_items)
        if n_total == 0:
            return
        
        # 1) 为每个样本提取前缀并分配
        train_idx: List[int] = []
        val_idx: List[int] = []
        test_idx: List[int] = []
        
        for idx, item in enumerate(self.data_items):
            original_name = str(item.get("original_name", ""))
            prefix = self._extract_prefix_from_original_name(original_name)
            
            # 7.4: exclude 优先（例：loso_strict 的内层验证身份整段排除出 train）
            if exclude_prefixes and prefix in exclude_prefixes:
                continue
            # test 优先（如果一个前缀同时出现在 valid 和 test 中，进 test）
            if test_prefixes and prefix in test_prefixes:
                test_idx.append(idx)
            elif valid_prefixes and prefix in valid_prefixes:
                val_idx.append(idx)
            else:
                train_idx.append(idx)
        
        # 2) 根据当前 split 选择子集
        if self.split == "train":
            chosen = train_idx
        elif self.split == "val":
            chosen = val_idx
        elif self.split == "test":
            chosen = test_idx
        else:
            raise ValueError(f"Invalid split: {self.split}")
        
        # 3) 导出划分结果 xlsx（在切分 self.data_items 之前，用 _all_data_items_for_export）
        if export_path and self.split == "train":
            full_items = getattr(self, "_all_data_items_for_export", None)
            if full_items is not None:
                self._export_split_result(
                    export_path=export_path,
                    train_idx=train_idx,
                    val_idx=val_idx,
                    test_idx=test_idx,
                    full_items=full_items,
                )
        
        self.data_items = [self.data_items[i] for i in chosen]
    
    def _export_split_result(self, export_path: str, train_idx: List[int],
                              val_idx: List[int], test_idx: List[int],
                              full_items: List[Dict]) -> None:
        """导出数据集划分结果到 xlsx 文件。
        
        输出列: Set | Model | iOr | Scene | original_name | scene_person
        """
        
        import openpyxl as xl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        
        wb = xl.Workbook()
        ws = wb.active
        ws.title = "Split Result"
        
        # 表头
        headers = ["Set", "Model", "iOr", "Scene", "original_name", "scene_person"]
        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center")
        thin_border = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin"),
        )
        
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border
        
        # 颜色标记
        train_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")  # 绿
        val_fill = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")    # 蓝
        test_fill = PatternFill(start_color="F4B4C2", end_color="F4B4C2", fill_type="solid")   # 红
        
        set_indices = {"train": train_idx, "val": val_idx, "test": test_idx}
        set_fills = {"train": train_fill, "val": val_fill, "test": test_fill}
        
        row = 2
        for set_name, indices in set_indices.items():
            fill = set_fills[set_name]
            for idx in indices:
                item = full_items[idx]
                sp = str(item.get("scene_person", ""))
                oname = str(item.get("original_name", ""))
                
                # 解析 model, iOr, scene
                # model: 从 scene_person 提取前3字符如 f01, m05
                model = sp[:3] if len(sp) >= 3 else sp
                
                # iOr: scene_person 的第4字符
                ior = sp[3] if len(sp) >= 4 else ""
                
                # scene: 从 original_name 前缀中去掉 model+ior 前缀
                # original_name 如 f01ih3k_01 → 前缀 f01ih3k
                prefix = self._extract_prefix_from_original_name(oname)
                # 去掉 model+ior 部分（如 f01i），剩余即 scene
                model_ior = model + ior
                if prefix.startswith(model_ior):
                    scene = prefix[len(model_ior):]
                else:
                    scene = prefix
                
                row_data = [set_name, model, ior, scene, oname, sp]
                for col_idx, val in enumerate(row_data, 1):
                    cell = ws.cell(row=row, column=col_idx, value=val)
                    cell.fill = fill
                    cell.border = thin_border
                    cell.alignment = Alignment(vertical="center")
                row += 1
        
        # 设置列宽
        col_widths = [10, 10, 8, 14, 30, 14]
        for col_idx, w in enumerate(col_widths, 1):
            ws.column_dimensions[xl.utils.get_column_letter(col_idx)].width = w
        
        # 冻结首行
        ws.freeze_panes = "A2"
        
        # 添加统计 sheet
        ws2 = wb.create_sheet("Statistics")
        ws2.cell(row=1, column=1, value="Set").font = header_font
        ws2.cell(row=1, column=2, value="Count").font = header_font
        for r, (set_name, indices) in enumerate(set_indices.items(), 2):
            ws2.cell(row=r, column=1, value=set_name)
            ws2.cell(row=r, column=2, value=len(indices))
        ws2.cell(row=5, column=1, value="Total").font = Font(bold=True)
        ws2.cell(row=5, column=2, value=sum(len(v) for v in set_indices.values()))
        ws2.column_dimensions["A"].width = 12
        ws2.column_dimensions["B"].width = 10
        
        # 确保目录存在
        Path(export_path).parent.mkdir(parents=True, exist_ok=True)
        wb.save(export_path)
        logger.info(f"Split result exported to: {export_path}")
        logger.info(f"  train={len(train_idx)}, val={len(val_idx)}, test={len(test_idx)}")

    def __len__(self) -> int:
        """返回数据集大小"""
        return len(self.data_items)
    
    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        """
        获取一个数据样本
        
        Args:
            idx: 索引
            
        Returns:
            包含以下键的字典：
            - face_rgb: 人脸RGB图像张量
            - face_uv: 人脸UV数据张量
            - global_rgb: 全局流输入图像张量（当前与 face_rgb 相同）
            - preference_score: 喜好度评分
            - preference_center: 喜好中心(a*, b*)
            - metadata: 元数据
        """
        data_item = self.data_items[idx]
        
        # 加载人脸RGB图像与全局RGB图像（路径可能不同，但一一对应）
        if getattr(self, 'phase1', None) is not None:
            name = data_item['original_name']
            resize = self.transform.transforms[0]
            if not isinstance(resize, (ResizeKeepAspect, transforms.Resize)):
                raise ValueError('B1 requires the standard deterministic resize first')
            folder = f'{self.resize_mode}_{resize.size[0]}x{resize.size[1]}'
            cache = Path(__file__).resolve().parents[2]/'_local'/'b1_cache_v1'/folder
            face_rgb_img = self.phase1.cached(data_item['face_rgb_path'], name, resize, cache)
            global_rgb_img = self.phase1.cached(data_item['global_rgb_path'], name, resize, cache)
        else:
            face_rgb_img = Image.open(data_item['face_rgb_path']).convert('RGB')
            global_rgb_img = Image.open(data_item.get('global_rgb_path', data_item['face_rgb_path'])).convert('RGB')
        
        # B2: 加载场景级皮肤 mask（与 global_rgb 同尺寸），后面跟同样的 resize/flip/rotate
        skin_mask_img = None
        strict_mask = getattr(self, "formal", False) and getattr(self, "_skin_mask_pool", False)
        if strict_mask:
            skin_mask_img = read_required_mask(data_item, self._mask_root)
        elif getattr(self, "_skin_mask_pool", False) and data_item.get("mask_path"):
            try:
                skin_mask_img = Image.open(data_item["mask_path"]).convert("L")
            except Exception:
                skin_mask_img = None

        # 训练集：对 face_rgb 和 global_rgb 做完全一致的数据增强
        if self.split == 'train':
            face_input_size = (224, 224)
            if isinstance(self.transform, transforms.Compose):
                # 尝试从 config 派生的 transform 中推断输入尺寸（Resize 或 ResizeKeepAspect）
                for t in self.transform.transforms:
                    if isinstance(t, (transforms.Resize, ResizeKeepAspect)):
                        _s = getattr(t, "size", face_input_size)
                        face_input_size = _s if isinstance(_s, (tuple, list)) else (_s, _s)
                        break
            # Resize（F07: pad 模式 = 等比缩放 + 填充；stretch 模式 = 旧的非等比拉伸）
            if self.resize_mode == "pad":
                face_rgb = _resize_keep_aspect(face_rgb_img, face_input_size)
                global_rgb = _resize_keep_aspect(global_rgb_img, face_input_size)
                if skin_mask_img is not None:
                    skin_mask_pil = _resize_keep_aspect(skin_mask_img, face_input_size)
            else:
                face_rgb = F.resize(face_rgb_img, face_input_size)
                global_rgb = F.resize(global_rgb_img, face_input_size)
                if skin_mask_img is not None:
                    skin_mask_pil = F.resize(skin_mask_img, face_input_size)
            # 随机水平翻转（共同）
            # F15: 翻转概率从 transform 推断（没有 RandomHorizontalFlip ⇒ 不翻转），
            #      旧实现无条件 p=0.5，导致 AUGMENTATION.horizontal_flip 实际无效。
            flip_p = _infer_hflip_p(self.transform)
            if flip_p > 0.0 and torch.rand(1).item() < flip_p:
                face_rgb = F.hflip(face_rgb)
                global_rgb = F.hflip(global_rgb)
                if skin_mask_img is not None:
                    skin_mask_pil = skin_mask_pil.transpose(Image.FLIP_LEFT_RIGHT)
            # 随机旋转（共同）
            rotation_degree = 10
            if isinstance(self.transform, transforms.Compose):
                for t in self.transform.transforms:
                    if isinstance(t, transforms.RandomRotation):
                        rotation_degree = t.degrees if isinstance(t.degrees, (int, float)) else max(t.degrees)
                        break
            angle = float(torch.empty(1).uniform_(-rotation_degree, rotation_degree).item())
            face_rgb = F.rotate(face_rgb, angle)
            global_rgb = F.rotate(global_rgb, angle)
            if skin_mask_img is not None:
                skin_mask_pil = skin_mask_pil.rotate(angle, resample=Image.BILINEAR)
            # 颜色抖动（可选）：仅当 transform 中包含 ColorJitter 时才启用
            cj = None
            if isinstance(self.transform, transforms.Compose):
                for t in self.transform.transforms:
                    if isinstance(t, transforms.ColorJitter):
                        cj = t
                        break
            if cj is not None:
                if cj.brightness is not None:
                    brightness_range = cj.brightness
                    b_min, b_max = (
                        brightness_range
                        if isinstance(brightness_range, (list, tuple))
                        else (1 - brightness_range, 1 + brightness_range)
                    )
                    b_factor = float(torch.empty(1).uniform_(b_min, b_max).item())
                    face_rgb = F.adjust_brightness(face_rgb, b_factor)
                    global_rgb = F.adjust_brightness(global_rgb, b_factor)
                if cj.contrast is not None:
                    contrast_range = cj.contrast
                    c_min, c_max = (
                        contrast_range
                        if isinstance(contrast_range, (list, tuple))
                        else (1 - contrast_range, 1 + contrast_range)
                    )
                    c_factor = float(torch.empty(1).uniform_(c_min, c_max).item())
                    face_rgb = F.adjust_contrast(face_rgb, c_factor)
                    global_rgb = F.adjust_contrast(global_rgb, c_factor)
            # ToTensor + Normalize
            face_rgb = F.to_tensor(face_rgb)
            global_rgb = F.to_tensor(global_rgb)
            mean = [0.485, 0.456, 0.406]
            std = [0.229, 0.224, 0.225]
            face_rgb = F.normalize(face_rgb, mean, std)
            global_rgb = F.normalize(global_rgb, mean, std)
            if skin_mask_img is not None:
                skin_mask_t = F.to_tensor(skin_mask_pil)   # (1,H,W), [0,1]
        else:
            # 验证/测试集：无随机增强，直接应用相同的 transform
            # P0 修正：mask 必须与图像走**同一套几何**（pad 模式=等比补边，stretch=直接拉伸），
            # 旧代码用 interpolate 直接缩放到 224，与 pad 模式不对齐。
            if self.transform:
                face_rgb = self.transform(face_rgb_img)
                global_rgb = self.transform(global_rgb_img)
            else:
                face_rgb = transforms.ToTensor()(face_rgb_img)
                global_rgb = transforms.ToTensor()(global_rgb_img)
            if skin_mask_img is not None:
                target_size = tuple(face_rgb.shape[-2:])   # (H, W)
                if self.resize_mode == "pad":
                    gm_img = _resize_keep_aspect(skin_mask_img, target_size)
                else:
                    gm_img = F.resize(skin_mask_img, target_size)
                skin_mask_t = F.to_tensor(gm_img)   # (1,H,W)
                if skin_mask_t.shape[-2:] != target_size:
                    skin_mask_t = torch.nn.functional.interpolate(
                        skin_mask_t.unsqueeze(0), size=target_size,
                        mode="bilinear", align_corners=False).squeeze(0)

        
        face_uv = None
        if self.load_uv:
            # 加载UV数据
            face_uv = self._load_npy_fix(data_item['face_uv_path'])
            face_uv = torch.from_numpy(face_uv).float()

            # 确保UV数据是正确的形状 (C, H, W)
            if len(face_uv.shape) == 2:
                face_uv = face_uv.unsqueeze(0)  # 添加通道维度
            elif len(face_uv.shape) == 3 and face_uv.shape[-1] == 2:
                face_uv = face_uv.permute(2, 0, 1)  # (H, W, C) -> (C, H, W)

            if self.uv_is_hist:
                # 预计算的 UV histogram（例如 2 x bins x bins），无需 resize/归一化。
                with torch.no_grad():
                    face_uv = torch.nan_to_num(face_uv, nan=0.0, posinf=0.0, neginf=0.0)
            else:
                # 调整UV数据大小以匹配RGB图像
                if face_uv.shape[-2:] != face_rgb.shape[-2:]:
                    # 使用插值调整UV数据大小
                    face_uv = torch.nn.functional.interpolate(
                        face_uv.unsqueeze(0),
                        size=face_rgb.shape[-2:],
                        mode='bilinear',
                        align_corners=False
                    ).squeeze(0)

                if self.uv_log_ratio:
                    # 为 log(R/G)/log(B/G) 的后续处理保留原始比例信息，不做每样本 min-max。
                    with torch.no_grad():
                        face_uv = torch.nan_to_num(face_uv, nan=1.0, posinf=1.0, neginf=1.0)
                        face_uv = face_uv.clamp_min(1e-6)
                else:
                    # 归一化UV数据到[0,1]（若检测到越界则做min-max归一化；并修正 NaN/Inf）
                    with torch.no_grad():
                        # 替换 NaN/Inf 为合理值，避免传播
                        face_uv = torch.nan_to_num(face_uv, nan=0.5, posinf=1.0, neginf=0.0)
                        uv_min = face_uv.amin(dim=(-2, -1), keepdim=True)
                        uv_max = face_uv.amax(dim=(-2, -1), keepdim=True)
                        if (uv_min < -1e-3).any() or (uv_max > 1 + 1e-3).any():
                            denom = (uv_max - uv_min).clamp_min(1e-6)
                            face_uv = (face_uv - uv_min) / denom
                        face_uv = face_uv.clamp(0.0, 1.0)
        
        # 准备标签
        preference_score = torch.tensor([data_item['preference_score']], dtype=torch.float32)
        preference_L = torch.tensor([data_item.get('preference_L', 50.0)], dtype=torch.float32)
        preference_center = torch.tensor(data_item['preference_center'], dtype=torch.float32)
        
        # 不返回metadata，因为它包含字符串，会导致batch化问题
        out = {
            'face_rgb': face_rgb,
            'global_rgb': global_rgb,
            'preference_score': preference_score,
            'preference_L': preference_L,
            'preference_center': preference_center,
            'lab_point': torch.tensor(data_item.get('lab_point', (np.nan,) * 3),
                          dtype=torch.float32),                     # A13/A14/A15
        }
        # A13 修正: 每属性目标（score 与 lab_center），multi-head 训练时使用
        if getattr(self, 'pair_keys', False):
            out['original_name'] = data_item['original_name']
        if data_item.get('attribute_scores'):
            out['attribute_scores'] = torch.tensor(data_item['attribute_scores'], dtype=torch.float32)
            out['attribute_lab'] = torch.tensor(data_item['attribute_lab'], dtype=torch.float32)
            # 1=有效 / 0=未测；trainer 用它做 loss_mask（缺失 full_v3_loss_mask 的这一环就会 NaN）
            out['attribute_mask'] = torch.tensor(data_item.get('attribute_mask', ()), dtype=torch.float32)
        # Phase 0: Statistical Stream — 预计算的统计特征 (11-D tensor, no string)
        if 'stat_features' in data_item:
            out['stat_features'] = data_item['stat_features']
        if face_uv is not None:
            out['face_uv'] = face_uv
        # P0 修正（审计 2026-12-21）：开启 B2 时**恒定返回** skin_mask 键，避免混批
        # （有 mask 的样本有键、缺 mask 的样本没键 → collate 报错 / 样本被丢）。
        # 缺失/读取失败的样本用「全 1 mask」（= 平均池化，等价于未启用 B2），并计数。
        if getattr(self, "_skin_mask_pool", False):
            if skin_mask_img is not None:
                if strict_mask:
                    check_transformed_mask(skin_mask_t, data_item)
                out['skin_mask'] = skin_mask_t
            else:
                out['skin_mask'] = torch.ones_like(face_rgb[:1])   # (1,H,W) 全 1
                self._skin_mask_missing = getattr(self, "_skin_mask_missing", 0) + 1
        return out


def get_data_transforms(config: Dict, split: str = 'train') -> transforms.Compose:
    """
    获取数据变换
    
    Args:
        config: 配置字典
        split: 数据集划分
        
    Returns:
        变换组合
    """
    # 从配置中获取必要的参数
    face_input_size = tuple(config.get('FACE_INPUT_SIZE', (224, 224)))
    augmentation = config.get('AUGMENTATION', {})
    # F07: "pad"（默认，等比缩放+填充，不改变长宽比）| "stretch"（旧行为，强制拉伸）
    _resize_mode = str(config.get("IMAGE_RESIZE_MODE", "pad")).lower().strip()
    _resize_op = (ResizeKeepAspect(face_input_size) if _resize_mode == "pad"
                  else transforms.Resize(face_input_size))

    if split == 'train':
        # 训练集增强
        transform_list = [
            _resize_op,
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=augmentation.get('rotation_degree', 10)),
            transforms.ColorJitter(
                brightness=augmentation.get('brightness_range', (0.8, 1.2)),
                contrast=augmentation.get('contrast_range', (0.8, 1.2))
            ),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406],
                               std=[0.229, 0.224, 0.225])
        ]
        if not bool(augmentation.get("enable_color_jitter", True)):
            transform_list = [t for t in transform_list if not isinstance(t, transforms.ColorJitter)]
        # F15: AUGMENTATION.horizontal_flip 现在真的生效（旧实现无论配置如何都以 p=0.5 翻转）
        if not bool(augmentation.get("horizontal_flip", True)):
            transform_list = [t for t in transform_list
                              if not isinstance(t, transforms.RandomHorizontalFlip)]
    else:
        # 验证/测试集：仅基本预处理
        transform_list = [
            _resize_op,
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406],
                               std=[0.229, 0.224, 0.225])
        ]
    
    return transforms.Compose(transform_list)


def create_data_loaders(config: Dict) -> Tuple[DataLoader, DataLoader, DataLoader]:
    """
    创建数据加载器
    
    Args:
        config: 配置字典
        
    Returns:
        训练、验证、测试数据加载器
    """
    # 从配置字典中获取必要的值
    face_rgb_root = Path(config['FACE_RGB_ROOT'])
    face_uv_root = Path(config['FACE_UV_ROOT'])
    gt_excel_path = Path(config['GT_EXCEL_PATH'])
    # 全局RGB根目录优先使用 GLOBAL_RGB_ROOT，若未提供则退回 FACE_RGB_ROOT
    global_rgb_root = Path(config.get('GLOBAL_RGB_ROOT', config['FACE_RGB_ROOT']))
    random_seed = config['RANDOM_SEED']
    train_ratio = config['TRAIN_RATIO']
    val_ratio = config['VAL_RATIO']
    test_ratio = config['TEST_RATIO']
    batch_size = config['TRAINING']['batch_size']
    split_strategy = config.get("SPLIT_STRATEGY", "stable_by_id_hash")
    strict_split = bool(config.get("STRICT_SPLIT", False))     # F03
    allowed_scenes = config.get("SCENES", None)
    
    # manual_prefix 策略专用配置
    valid_prefixes = config.get("VALID_PREFIXES", None)
    test_prefixes = config.get("TEST_PREFIXES", None)
    exclude_prefixes = config.get("EXCLUDE_PREFIXES", None)   # 7.4: loso_strict 内层身份整段排除
    split_export_path = config.get("SPLIT_EXPORT_PATH", None)

    # v3 is RGB-only, skip loading UV to reduce CPU/I/O overhead.
    model_variant = str(config.get("MODEL_VARIANT", "v1")).lower().strip()
    load_uv = model_variant != "v3"
    uv_is_hist = bool(config.get("FACE_UV_IS_HIST", False))
    uv_log_ratio = bool(((config.get("MODEL", {}) or {}).get("face_stream", {}) or {}).get("uv_log_ratio", False))

    dl_cfg = config.get("DATALOADER", {}) or {}
    num_workers = int(dl_cfg.get("num_workers", 0))
    pin_memory = bool(dl_cfg.get("pin_memory", True))
    persistent_workers = bool(dl_cfg.get("persistent_workers", False)) if num_workers > 0 else False
    prefetch_factor = int(dl_cfg.get("prefetch_factor", 2)) if num_workers > 0 else None

    # 读取编号选择（可为 'all'/None 或 列表）
    train_ids = config.get('TRAIN_IDS', None)
    test_ids = config.get('TEST_IDS', None)
    # 若未显式提供 TEST_IDS，则默认与 TRAIN_IDS 一致，确保三者使用同一编号过滤
    norm_train_ids = FacialPreferenceDataset._normalize_ids(train_ids)
    norm_test_ids = FacialPreferenceDataset._normalize_ids(test_ids)
    if norm_test_ids is None and norm_train_ids is not None:
        norm_test_ids = norm_train_ids
    
    # 获取数据变换
    train_transform = get_data_transforms(config, 'train')
    val_transform = get_data_transforms(config, 'val')
    test_transform = get_data_transforms(config, 'test')
    
    # 创建数据集
    # manual_prefix 策略下：如果配置了 TRAIN_IDS（如按人种过滤），保留用于编号范围限制；
    # 前缀已精确控制 train/val/test 分配，编号过滤只用于限定数据范围
    _train_ids = norm_train_ids
    _test_ids = norm_test_ids
    color = {"formal": bool(config.get("FORMAL"))}
    if config.get('PRIOR_COLOR_ADAPTER', 'none') != 'none':
        from .phase1 import Phase1
        color['phase1'] = Phase1(config['PHASE1_DIR'], config['PRIOR_COLOR_ADAPTER'])
    if config.get('PRIOR_SKIN_MASK_POOL', False):          # B2
        color['_skin_mask_pool'] = True
    
    train_dataset = FacialPreferenceDataset(
        **color,
        face_rgb_root=face_rgb_root,
        face_uv_root=face_uv_root,
        gt_excel_path=gt_excel_path,
        split='train',
        transform=train_transform,
        seed=random_seed,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
        allowed_ids=_train_ids,
        global_rgb_root=global_rgb_root,
        split_strategy=split_strategy,
        strict_split=strict_split,
        load_uv=load_uv,
        uv_is_hist=uv_is_hist,
        uv_log_ratio=uv_log_ratio,
        allowed_scenes=allowed_scenes,
        valid_prefixes=valid_prefixes,
        exclude_prefixes=exclude_prefixes,
        test_prefixes=test_prefixes,
        split_export_path=split_export_path,  # 只在 train 时导出
        lab_point_csv=config.get("LAB_POINT_CSV"),     # A13/A14/A15
        attribute_gt_dir=config.get("ATTRIBUTE_GT_DIR"),      # A13 修正: 每属性 GT
        attribute_names=config.get("ATTRIBUTE_HEAD_NAMES"),   # A13 修正
        nan_handling=str(config.get("NAN_HANDLING", "loss_mask")),   # F09
        image_resize_mode=str(config.get("IMAGE_RESIZE_MODE", "pad")),   # F07
        mask_root=config.get("MASK_ROOT"),                            # F37
    )
    
    val_dataset = FacialPreferenceDataset(
        **color,
        face_rgb_root=face_rgb_root,
        face_uv_root=face_uv_root,
        gt_excel_path=gt_excel_path,
        split='val',
        transform=val_transform,
        seed=random_seed,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
        allowed_ids=_train_ids,
        global_rgb_root=global_rgb_root,
        split_strategy=split_strategy,
        strict_split=strict_split,
        load_uv=load_uv,
        uv_is_hist=uv_is_hist,
        uv_log_ratio=uv_log_ratio,
        allowed_scenes=allowed_scenes,
        valid_prefixes=valid_prefixes,
        exclude_prefixes=exclude_prefixes,
        test_prefixes=test_prefixes,
        split_export_path=None,  # 不重复导出
        lab_point_csv=config.get("LAB_POINT_CSV"),     # A13/A14/A15
        attribute_gt_dir=config.get("ATTRIBUTE_GT_DIR"),      # A13 修正: 每属性 GT
        attribute_names=config.get("ATTRIBUTE_HEAD_NAMES"),   # A13 修正
        nan_handling=str(config.get("NAN_HANDLING", "loss_mask")),   # F09
        image_resize_mode=str(config.get("IMAGE_RESIZE_MODE", "pad")),   # F07
        mask_root=config.get("MASK_ROOT"),                            # F37
    )
    
    test_dataset = FacialPreferenceDataset(
        **color,
        face_rgb_root=face_rgb_root,
        face_uv_root=face_uv_root,
        gt_excel_path=gt_excel_path,
        split='test',
        transform=test_transform,
        seed=random_seed,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
        allowed_ids=_test_ids,
        global_rgb_root=global_rgb_root,
        split_strategy=split_strategy,
        strict_split=strict_split,
        load_uv=load_uv,
        uv_is_hist=uv_is_hist,
        uv_log_ratio=uv_log_ratio,
        allowed_scenes=allowed_scenes,
        valid_prefixes=valid_prefixes,
        exclude_prefixes=exclude_prefixes,
        test_prefixes=test_prefixes,
        split_export_path=None,  # 不重复导出
        lab_point_csv=config.get("LAB_POINT_CSV"),     # A13/A14/A15
        attribute_gt_dir=config.get("ATTRIBUTE_GT_DIR"),      # A13 修正: 每属性 GT
        attribute_names=config.get("ATTRIBUTE_HEAD_NAMES"),   # A13 修正
        nan_handling=str(config.get("NAN_HANDLING", "loss_mask")),   # F09
        image_resize_mode=str(config.get("IMAGE_RESIZE_MODE", "pad")),   # F07
        mask_root=config.get("MASK_ROOT"),                            # F37
    )
    
    # 创建数据加载器
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=not config.get("LOCKED_EVAL_ONLY", False),
        num_workers=num_workers,
        pin_memory=pin_memory,
        persistent_workers=persistent_workers,
        prefetch_factor=prefetch_factor,
        drop_last=True  # 丢弃最后一个不完整的batch
    )
    
    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=pin_memory,
        persistent_workers=persistent_workers,
        prefetch_factor=prefetch_factor,
    )
    
    test_loader = DataLoader(
        test_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=pin_memory,
        persistent_workers=persistent_workers,
        prefetch_factor=prefetch_factor,
    )
    
    return train_loader, val_loader, test_loader
