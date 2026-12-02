# 跨域适配附录：完整代码实现

> 配合 `cross_domain_adaptation_skin_guide.md` 使用

---

## A. cross_race_test.py（Route 0 交叉测试脚本）

```python
"""
跨种族泛化测试：用 race_X 的 best_model.pth 测试 race_Y 的全部 test set

用法: python predict_p/cross_race_test.py --src-race CA --tgt-race AS \
        --data-root /root/autodl-tmp \
        --output-root /root/autodl-tmp/deepskin/predict_p/output/cross_race_baseline
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
import torch
from scipy.stats import pearsonr
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from predict_p.config import Config
from predict_p.data.dataset import skinDataset
from predict_p.models.network import get_model
from predict_p.train import _apply_race_overrides, _apply_model_variant_overrides


def evaluate(src_race, tgt_race, config, model, device):
    """用 src_race 模型评估 tgt_race test set"""
    from copy import deepcopy
    tgt_cfg = deepcopy(config)
    _apply_race_overrides(tgt_cfg, tgt_race)

    ds = skinDataset(
        face_rgb_root=tgt_cfg["GLOBAL_RGB_ROOT"].replace("rendered_2max", "rendered_face"),
        face_uv_root=tgt_cfg.get("FACE_UV_ROOT", ""),
        global_rgb_root=tgt_cfg["GLOBAL_RGB_ROOT"],
        gt_excel_path=tgt_cfg["GT_EXCEL_PATH"],
        split="test",
        train_ids=tgt_cfg.get("TRAIN_IDS"),
        test_ids=tgt_cfg.get("TEST_IDS"),
        split_strategy=tgt_cfg["SPLIT_STRATEGY"],
        valid_prefixes=set(tgt_cfg.get("VALID_PREFIXES", [])),
        test_prefixes=set(tgt_cfg.get("TEST_PREFIXES", [])),
        augment=False,
        face_input_size=(224, 224),
    )
    loader = DataLoader(ds, batch_size=64, shuffle=False, num_workers=0)

    all_preds, all_gts = [], []
    model.eval()
    with torch.no_grad():
        for batch in loader:
            if "face_rgb" not in batch:
                batch["face_rgb"] = batch["global_rgb"]
            fr = batch["face_rgb"].to(device)
            gr = batch["global_rgb"].to(device)
            outputs = model(fr, gr)
            pred = outputs[0].cpu().numpy().flatten()
            gt = batch["preference_score"].cpu().numpy()
            all_preds.append(pred); all_gts.append(gt)

    preds = np.concatenate(all_preds); gts = np.concatenate(all_gts)
    r, p = pearsonr(preds, gts)
    mae = float(np.mean(np.abs(preds - gts)))
    return {"src": src_race, "tgt": tgt_race, "Pearson_r": float(r), "MAE": mae, "N": len(preds)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-race", choices=["CA","AS","SA","AF"], required=True)
    parser.add_argument("--tgt-race", choices=["CA","AS","SA","AF"], required=True)
    parser.add_argument("--data-root", type=str, required=True)
    parser.add_argument("--output-root", type=str, required=True)
    parser.add_argument("--model-variant", default="v3")
    parser.add_argument("--rgb-backbone", default="resnet50")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    config = Config.get_config_dict()
    config["OUTPUT_ROOT"] = args.output_root
    config["GLOBAL_RGB_ROOT"] = str(Path(args.data_root) / "rendered_2max")
    config["FACE_RGB_ROOT"] = str(Path(args.data_root) / "rendered_face")
    config["GT_EXCEL_PATH"] = str(Path(args.data_root) / "gt" / "Preference_non_model_gt.xlsx")
    config["MODEL_VARIANT"] = args.model_variant
    config["MODEL"]["face_stream"]["rgb_backbone"] = args.rgb_backbone
    _apply_model_variant_overrides(config)

    ckpt = Path(args.output_root) / f"predict_p_{args.src_race}" / "checkpoints" / "best_model.pth"
    if not ckpt.exists():
        raise FileNotFoundError(f"未找到 {ckpt}")

    device = torch.device(args.device)
    model = get_model(config)
    state = torch.load(ckpt, map_location=device)
    model.load_state_dict(state.get("model_state_dict", state), strict=False)
    model = model.to(device)

    results = evaluate(args.src_race, args.tgt_race, config, model, device)
    print(json.dumps(results, indent=2))

    out_dir = Path(args.output_root) / "cross_race_results"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / f"{args.src_race}_to_{args.tgt_race}.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
```

---

## B. DSBN 完整实现（Route 1 核心模块）

### B.1 `predict_p/models/dsbn.py`（新建文件）

```python
"""Domain-Specific Batch Normalization (LIQA风格)"""
import torch
import torch.nn as nn


class DomainSpecificBN2d(nn.Module):
    """每 domain 独立 BN。仅在前向时根据 domain_id 选择对应 BN。"""
    def __init__(self, num_domains, num_features, eps=1e-5, momentum=0.1):
        super().__init__()
        self.bns = nn.ModuleList([
            nn.BatchNorm2d(num_features, eps=eps, momentum=momentum)
            for _ in range(num_domains)
        ])
        self.num_domains = num_domains

    def forward(self, x, domain_id):
        """x:(B,C,H,W), domain_id:(B,) int"""
        if domain_id is None:
            return self.bns[0](x)  # fallback
        out = torch.zeros_like(x)
        for d in range(self.num_domains):
            mask = (domain_id == d)
            if mask.any():
                out[mask] = self.bns[d](x[mask])
        return out


class DomainSpecificBN1d(nn.Module):
    """1D 版本, 用于全连接层后的BN"""
    def __init__(self, num_domains, num_features, eps=1e-5, momentum=0.1):
        super().__init__()
        self.bns = nn.ModuleList([
            nn.BatchNorm1d(num_features, eps=eps, momentum=momentum)
            for _ in range(num_domains)
        ])
        self.num_domains = num_domains

    def forward(self, x, domain_id):
        if domain_id is None:
            return self.bns[0](x)
        out = torch.zeros_like(x)
        for d in range(self.num_domains):
            mask = (domain_id == d)
            if mask.any():
                out[mask] = self.bns[d](x[mask])
        return out


def replace_bn_with_dsbn(module, num_domains=4, prefix=""):
    """递归替换模块中所有 BN2d → DSBN2d（保持原有 affine 参数）"""
    for name, child in module.named_children():
        full_name = f"{prefix}.{name}" if prefix else name
        if isinstance(child, nn.BatchNorm2d):
            dsbn = DomainSpecificBN2d(num_domains, child.num_features,
                                      child.eps, child.momentum)
            # 复制原 BN 参数到所有 domain
            for d in range(num_domains):
                dsbn.bns[d].weight.data.copy_(child.weight.data)
                dsbn.bns[d].bias.data.copy_(child.bias.data)
                dsbn.bns[d].running_mean.copy_(child.running_mean)
                dsbn.bns[d].running_var.copy_(child.running_var)
            setattr(module, name, dsbn)
        elif isinstance(child, nn.BatchNorm1d):
            dsbn = DomainSpecificBN1d(num_domains, child.num_features,
                                       child.eps, child.momentum)
            for d in range(num_domains):
                dsbn.bns[d].weight.data.copy_(child.weight.data)
                dsbn.bns[d].bias.data.copy_(child.bias.data)
                dsbn.bns[d].running_mean.copy_(child.running_mean)
                dsbn.bns[d].running_var.copy_(child.running_var)
            setattr(module, name, dsbn)
        else:
            replace_bn_with_dsbn(child, num_domains, full_name)
```

### B.2 `face_stream.py` 改造要点

在 `RGBBranch.__init__` 末尾加一行：

```python
# 在 face_stream.py 的 RGBBranch.__init__ 末尾
from predict_p.models.dsbn import replace_bn_with_dsbn
replace_bn_with_dsbn(self.backbone, num_domains=4)
```

然后在 `RGBBranch.forward` 中接收 `domain_id`：

```python
def forward(self, x, domain_id=None):
    # 如果backbone已改为DSBN, 需要传递domain_id
    # 简单做法：在backbone的每个DSBN层注入domain_id
    # 复杂做法：用hook注入 → 推荐用forward_hook
    return self.backbone(x)  # DSBN内部处理domain_id
```

> **注意**：DSBN 注入 backbone 后，每个 BN 层都需要接收 `domain_id`。推荐方案是：在每个 DSBN 的 forward 中用 `torch.no_grad` 设置当前 domain_id 作为模块属性（`self.current_domain = domain_id`），这样 backbone 原 forward 不需要改动。

---

## C. SkinSFUDA 完整实现（Route 3 核心）

### `predict_p/sfuda.py`（新建文件）

```python
"""
LIQA 风格的 Source-Free Unsupervised Domain Adaptation
用于将训练好的源种族模型适配到目标种族
"""
from __future__ import annotations
import torch
import torch.nn as nn
import numpy as np
from pathlib import Path
from torch.utils.data import DataLoader
from scipy.stats import pearsonr


class SkinSFUDA:
    """
    LIQA风格的SFUDA适配器。
    
    只优化 DSBN 的 γ, β (affine参数)，冻结其余所有参数。
    三个自监督损失: Entropy + Diversity + Gaussian Regularization
    
    用法:
        adapter = SkinSFUDA(model, dsbn_params, num_domains=4)
        adapter.adapt(target_loader, epochs=10, lr=1e-4)
        # 评估
        results = adapter.evaluate(test_loader)
    """
    
    def __init__(self, model, dsbn_param_names=None, num_domains=4, target_domain=0):
        self.model = model
        self.num_domains = num_domains
        self.target_domain = target_domain
        
        # 识别 DSBN 参数
        if dsbn_param_names is None:
            dsbn_param_names = [n for n, p in model.named_parameters() 
                               if '.bns.' in n and 'weight' in n or 'bias' in n]
        
        # 冻结所有参数，只解冻 DSBN 的 affine
        for n, p in model.named_parameters():
            p.requires_grad_(n in dsbn_param_names)
        
        self.dsbn_params = [p for n, p in model.named_parameters() 
                           if n in dsbn_param_names]
        self.n_trainable = sum(p.numel() for p in self.dsbn_params)
        print(f"[SFUDA] Trainable params: {self.n_trainable} / "
              f"{sum(p.numel() for p in model.parameters())} "
              f"({100*self.n_trainable/sum(p.numel() for p in model.parameters()):.2f}%)")
    
    def compute_loss(self, preds):
        """
        LIQA Eq.(8-10): 三个自监督损失
        
        Args:
            preds: (B, 1) 或 (B, N_attrs) 模型预测
        Returns:
            scalar loss
        """
        probs = preds.sigmoid().clamp(1e-8, 1 - 1e-8)
        
        # 1) 熵最小化: 单样本预测要自信
        L_ent = -(probs * probs.log() + (1 - probs) * (1 - probs).log()).mean()
        
        # 2) 多样性最大化: batch内预测分布要分散
        batch_mean = probs.mean()
        L_div = batch_mean * (batch_mean + 1e-8).log()  # 最大化 → 取负
        
        # 3) 高斯正则: 约束评分分布
        mu = probs.mean()
        sigma = probs.std()
        L_gau = (mu - 0.5) ** 2 + (sigma - 0.15) ** 2
        
        # LIQA 权重: λ_div=0.3, λ_gau=0.1
        return L_ent - 0.3 * L_div + 0.1 * L_gau, {
            "L_ent": L_ent.item(), "L_div": L_div.item(), "L_gau": L_gau.item()
        }
    
    def adapt(self, target_loader, epochs=10, lr=1e-4, verbose=True):
        """无监督域适应: 只用目标域图片，不用任何标签"""
        optimizer = torch.optim.Adam(self.dsbn_params, lr=lr)
        
        for epoch in range(epochs):
            self.model.train()
            total_loss = 0
            for batch in target_loader:
                face_rgb = batch.get("face_rgb", batch.get("global_rgb"))
                global_rgb = batch.get("global_rgb", face_rgb)
                face_rgb = face_rgb.cuda()
                global_rgb = global_rgb.cuda()
                
                outputs = self.model(face_rgb, global_rgb)
                if isinstance(outputs, (list, tuple)):
                    outputs = outputs[0]
                
                loss, loss_dict = self.compute_loss(outputs)
                
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                total_loss += loss.item()
            
            if verbose and (epoch % 5 == 0 or epoch == epochs - 1):
                print(f"[SFUDA] Epoch {epoch+1}/{epochs} | "
                      f"Loss: {total_loss/len(target_loader):.4f}")
    
    def evaluate(self, test_loader):
        """在有标签的测试集上评估 Pearson r"""
        self.model.eval()
        all_preds, all_gts = [], []
        with torch.no_grad():
            for batch in test_loader:
                face_rgb = batch.get("face_rgb", batch.get("global_rgb")).cuda()
                global_rgb = batch.get("global_rgb", face_rgb).cuda()
                outputs = self.model(face_rgb, global_rgb)
                if isinstance(outputs, (list, tuple)):
                    outputs = outputs[0]
                all_preds.append(outputs.cpu().numpy().flatten())
                all_gts.append(batch["preference_score"].cpu().numpy())
        
        preds = np.concatenate(all_preds)
        gts = np.concatenate(all_gts)
        r, p = pearsonr(preds, gts)
        mae = float(np.mean(np.abs(preds - gts)))
        return {"Pearson_r": float(r), "MAE": mae, "N": len(preds)}
```

### 使用示例

```python
# train_sfuda_experiment.py
from predict_p.sfuda import SkinSFUDA

# 1) 加载源模型 (如 CA 训练好的)
model = get_model(config)
model.load_state_dict(torch.load("path/to/CA_best_model.pth"))

# 2) 创建目标域的 DataLoader (如 AF, 只加载图片, 不要标签)
target_loader = DataLoader(af_train_dataset, batch_size=64, shuffle=True)

# 3) SFUDA 适应
adapter = SkinSFUDA(model, num_domains=4, target_domain=3)  # 3=AF
adapter.adapt(target_loader, epochs=10, lr=1e-4)

# 4) 评估
af_test_loader = DataLoader(af_test_dataset, batch_size=64)
results_after = adapter.evaluate(af_test_loader)
print(f"After SFUDA: Pearson_r={results_after['Pearson_r']:.4f}")

# 5) 对比 baseline (NoAdapt)
model_no_adapt = get_model(config)
model_no_adapt.load_state_dict(torch.load("path/to/CA_best_model.pth"))
# ... 直接 evaluate → results_before
# Δ = results_after.Pearson_r - results_before.Pearson_r
```

---

## D. 实验批量运行脚本

```bash
#!/bin/bash
# run_all_cross_domain.sh — 批量跑所有跨域实验
set -e

DATA=/root/autodl-tmp
OUT=/root/autodl-tmp/deepskin/predict_p/output

# ===== Route 0: Cross-Race Zero-Shot =====
echo "=== Route 0: Cross-Race Zero-Shot ==="
for SRC in CA AS SA AF; do
  for TGT in CA AS SA AF; do
    if [ "$SRC" != "$TGT" ]; then
      echo "  Testing: $SRC → $TGT"
      python predict_p/cross_race_test.py \
        --src-race $SRC --tgt-race $TGT \
        --data-root $DATA --output-root $OUT/cross_race_baseline \
        --rgb-backbone resnet50
    fi
  done
done

# 汇总结果
python -c "
import json, glob
results = {}
for f in glob.glob('$OUT/cross_race_baseline/cross_race_results/*.json'):
    d = json.load(open(f))
    results[f'{d[\"src\"]}→{d[\"tgt\"]}'] = round(d['Pearson_r'], 4)
# 打印 4×4 矩阵
races = ['CA','AS','SA','AF']
print('Cross-Race Pearson r Matrix (ResNet50):')
print('     ' + '    '.join(races))
for src in races:
    row = [src]
    for tgt in races:
        if src == tgt:
            row.append('  -  ')
        else:
            row.append(f'{results.get(f\"{src}→{tgt}\",0):.3f}')
    print('  '.join(row))
"

echo "=== Done ==="
```
