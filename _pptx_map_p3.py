# -*- coding: utf-8 -*-
"""翻译映射 part3：Slide 15-21（对比、STIM、模型、消融）"""
T3 = {
    # === Slide 15 ===
    "Comparison with Exp.1, Exp.2, and Prior Studies": "与实验1、实验2及先前研究的对比",
    "Fig.1 Scene category comparison: Exp.2 vs. Exp.3": "图1 场景类别对比：实验2 vs. 实验3",
    "Fig.2 Comparison with prior studies": "图2 与先前研究的对比",

    # === Slide 16: STIM-Statistical ===
    "STIM-Statistical (STIM: SKin Tone Impression Model)": "STIM-统计（STIM：肤色印象模型）",
    "Figure 1 STIM-Statistical flow chart.": "图1 STIM-统计流程图。",

    # === Slide 17: Model Performance ===
    "Model Performance": "模型性能",
    "Table 1: Model performance evaluation": "表1：模型性能评估",
    "Table 2: Cross—study CIEDE2000 ΔE matrix": "表2：跨研究 CIEDE2000 ΔE 矩阵",
    "Table 3: Pearson r by scene after adaptation (Asian)": "表3：自适应后各场景的 Pearson r（亚洲人）",
    "Table 4: Contribution of each modeling decision": "表4：各建模决策的贡献",
    "Contribution of each modeling decision": "各建模决策的贡献",
    "Scene adaptation (main)": "场景自适应（主模型）",
    "Remove scene adaptation": "去除场景自适应",
    "Default CAT16 adaptation": "默认 CAT16 自适应",
    "Remove ethnicity classification": "去除族裔分类",
    "Remove lightness adaptation": "去除明度自适应",
    "Lab": "实验室",
    "Real Scene": "实景",
    "Note: Rows = prediction method; Columns = test data.": "注：行=预测方法；列=测试数据。",
    "Tian et al. [25]": "Tian 等 [25]",
    "Peng et al. [36]": "Peng 等 [36]",
    "Cao et al. [27]": "Cao 等 [27]",
    "This Study": "本研究",
    "Ethnicity": "族裔",
    "Preferred": "偏好",
    "Attractive": "吸引力",
    "Healthy": "健康感",
    "Feminine": "女性化",
    "Ruddy": "红润",
    "Fair": "白皙",
    "Harmony": "和谐感",
    "Fidelity": "熟悉感",
    "Young": "年轻感",
    "Cooperative": "合作性",
    "Youthful": "年轻感",
    "Fidelitous": "熟悉感",
    "Harmonious": "和谐感",
    "Preference": "偏好",
    "Attractiveness": "吸引力",
    "Before": "自适应前",
    "After": "自适应后",
    "Before Adaptation": "自适应前",
    "After Adaptation": "自适应后",

    # === Slide 18 ===
    "Table 1: Pearson r between predicted and actual values under different illumination":
        "表1：不同照明条件下预测值与实际值的 Pearson r",
    "Fig.1 Rendering comparison: our model vs. prior studies for Asian preference":
        "图1 渲染对比：本模型 vs. 先前研究（亚洲人偏好）",
    "High": "高照度",
    "Mid": "中照度",
    "Low": "低照度",
    "Mean": "均值",

    # === Slide 19: STIM-CNN ===
    "STIM-CNN": "STIM-CNN",
    "Figure 1 Deepskin Model Architecture": "图1 Deepskin 模型架构",
    "Face Stream": "人脸流",
    "Global Stream": "全局流",
    "Fusion Module": "融合模块",
    "Multi-head": "多头",
    "Backbone": "骨干网络",
    "Concat": "拼接",

    # === Slide 20: Ablation ===
    "Table 1 Ablation Study Results": "表1 消融实验结果",
    "Ablation dimensions: Loss (MSCMAN Loss) → Backbone (MobileNetV3 / ResNet50 / ViT-B/16) → Fusion (Cross-Attn / SE-Gated) → Input (+UV / Face-only / +Stats)":
        "消融维度：损失（MSCMAN Loss）→ 骨干（MobileNetV3 / ResNet50 / ViT-B/16）→ 融合（Cross-Attn / SE-Gated）→ 输入（+UV / 仅人脸 / +统计特征）",
    "MSCMAN Loss": "MSCMAN 损失",
    "Single Head": "单头",
    "Cross-Attn": "交叉注意力",
    "SE-Gated": "SE 门控",
    "Face-only": "仅人脸",
    "+Stats": "+统计特征",
    "Backbone variants replace face + global branches simultaneously; ViT-B/16 frozen (86M×2), only fusion & heads trained (~0.9M).":
        "骨干变体同时替换人脸与全局分支；ViT-B/16 冻结（86M×2），仅训练融合与输出头（约 0.9M）。",
    "Upper Bound: per-ethnicity best scene-conditioned r.": "上界：各族裔按场景条件的最佳 r。",
    "Ethnicity": "族裔",
    "STIM-Statistics": "STIM-统计",
    "STIM-CNN (Full)": "STIM-CNN（完整）",
    "Upper Bound": "上界",

    # === Slide 21: Baseline comparison ===
    "Table 1 STIM-Conventional, STIM-CNN vs. Other Algorithms: Performance Comparison":
        "表1 STIM-传统、STIM-CNN 与其他算法的性能对比",
    "Baseline selection: General aesthetics (NIMA) → General quality with attention (MANIQA) / ranking (TReS) → Face-specific quality (TOPIQ-NR-Face)":
        "基线选择：通用美学（NIMA）→ 带注意力的通用质量（MANIQA）/排序（TReS）→ 人脸专用质量（TOPIQ-NR-Face）",
    "NIMA": "NIMA",
    "MANIQA": "MANIQA",
    "TReS": "TReS",
    "TOPIQ-NR-Face": "TOPIQ-NR-Face",
    "All general IQA baselines collapse on African subset: MANIQA 0.66, TReS 0.64 .":
        "所有通用 IQA 基线在非洲人子集上失效：MANIQA 0.66，TReS 0.64。",
    "Our model achieves 0.98 on African subset.": "本模型在非洲人子集上达到 0.98。",
}
