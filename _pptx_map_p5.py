# -*- coding: utf-8 -*-
"""翻译映射 part5：补充修正 + Slide 级覆盖 + notes 翻译"""

# Slide 级覆盖：解决同一词在不同页语境不同的问题（如 Model=模特/模型）
SLIDE_OVERRIDES = {
    # slide index (1-based) -> {原文: 译文}
    8: {
        "Intra": "观察者内",
        "Inter": "观察者间",
        "STRESS (%)": "STRESS (%)",
        "Mean": "均值",
        "Max": "最大值",
        "Min": "最小值",
    },
    17: {
        "Model": "模型",
        "Tian et al.": "Tian 等",
        "Peng et al.": "Peng 等",
        "Cao et al.": "Cao 等",
        "Exp.2": "实验2",
        "This Study": "本研究",
        "Ethnicity": "族裔",
        "Mean": "均值",
        "Lab": "实验室",
        "Real Scene": "实景",
        "Scene": "场景",
        "Pref.": "偏好",
        "before": "自适应前",
        "after": "自适应后",
        "S. Asian": "南亚人",
    },
    18: {
        "Asian": "亚洲人",
        "Caucasian": "白种人",
        "S. Asian": "南亚人",
        "African": "非洲人",
        "Mean": "均值",
        "Ethnicity": "族裔",
    },
    20: {
        "Ethnicity": "族裔",
        "Mean": "均值",
        "S. Asian": "南亚人",
    },
    21: {
        "STIM-Conventional": "STIM-传统",
        "Ethnicity": "族裔",
        "Mean": "均值",
        "Asian": "亚洲人",
        "Caucasian": "白种人",
        "S. Asian": "南亚人",
        "African": "非洲人",
    },
    14: {
        "Feminine(-43.5%)": "女性化(-43.5%)",
    },
    9: {
        "CIEDE2000 ΔE": "CIEDE2000 ΔE",
    },
}

# 全局补充（不与其他页冲突）
EXTRA = {
    "Feminine(-43.5%)": "女性化(-43.5%)",
    "CIEDE2000 ΔE": "CIEDE2000 ΔE",
    "STIM-Conventional": "STIM-传统",
    "Multi-source acquisition of Rp: MODIS surface Rp→BGC-Argo calibration → horizontal interpolation to target position → vertical migration to target depth.":
        "Rp 的多源获取：MODIS 表层 Rp → BGC-Argo 校准 → 水平插值到目标位置 → 垂直迁移到目标深度。",
    "Thus enbale the acquisition 3D section data.": "从而实现三维剖面数据的获取。",
    # S24 带冒号整句
    "Task of retrieval: from Echo Signal S(z) obtain Diffuse Attenuation Coefficient Kd, Particulate Backscattering Coefficient bbp":
        "反演任务：从回波信号 S(z) 获取漫衰减系数 Kd、颗粒后向散射系数 bbp",
    "Core equation:": "核心方程：",
    "Source of Rp:": "Rp 的来源：",
    "Deconvolution:": "反卷积：",
    "Water depth refraction correction：": "水深折射校正：",
    "Where": "其中",
    "1) MODIS: covering the whole world, but only the surface layer":
        "1) MODIS：覆盖全球，但仅表层",
    "2) BGC-Argo site: full depth, sparse point": "2) BGC-Argo 站点：全深度，稀疏点",
}

# notes（备注页）英文翻译
NOTES = {
    # Slide 7
    "Ellipse results: ① Chroma increases linearly with lightness. ② Hue constant at ~50°. ③ After normalization, chroma matches PMCC — confirming relative coordinates are appropriate.":
        "椭圆结果：① 彩度随明度线性增加。② 色调角稳定在约 50°。③ 归一化后彩度与 PMCC 一致——证实相对坐标更合适。",
    "Trend fitting shows preference centers are redder than original skin; at high lightness, chroma deviates from linearity — separate modeling needed.":
        "趋势拟合表明偏好中心比原始肤色更红；在高明度下彩度偏离线性——需要单独建模。",
    # Slide 10
    "Indoor scenes: higher chroma and hue angle than outdoor. Night: larger hue angle. Dusk: lower chroma (likely due to backlighting).":
        "室内场景：彩度与色调角高于室外。夜景：色调角更大。黄昏：彩度更低（可能因逆光所致）。",
    "Self/other: strangers concentrated; model self-ratings more dispersed and closer to original skin.":
        "自我/他人：陌生观察者结果更集中；模特自我评价更分散且更接近原始肤色。",
    "Female models prefer higher saturation and larger hue angle with wider acceptance range.":
        "女性模特偏好更高饱和度和更大色调角，可接受范围更宽。",
    "Makeup: slight hue angle reduction but no significant difference.":
        "妆容：色调角略有减小，但无显著差异。",
    # Slide 12
    "CAT was applied before ellipse fitting. Fig.1 shows Asian preference centers before/after CAT.":
        "色适应变换（CAT）在椭圆拟合前应用。图1展示了亚洲人在 CAT 前后的偏好中心。",
    "Normalization removes illuminance-induced differences (a vs. c), but lighting direction differences remain (b vs. d).":
        "归一化消除了照度引起的差异（a vs. c），但光照方向差异仍然存在（b vs. d）。",
    # Slide 13
    "Hue angle: Asian > S. Asian ≈ African > Caucasian.":
        "色调角：亚洲人 > 南亚人 ≈ 非洲人 > 白种人。",
    "Indoor: higher chroma & hue than outdoor. Front-lit > side-lit > back-lit.":
        "室内：彩度与色调高于室外。正面受光 > 侧面受光 > 背面受光。",
    "Familiar observers: larger hue angles closer to original skin, influenced by model identity.":
        "熟悉观察者：色调角更大且更接近原始肤色，受模特身份影响。",
    # Slide 15
    "Preference center patterns across scenes are similar between Exp.2 and Exp.3.":
        "实验2与实验3的跨场景偏好中心分布模式相似。",
    "Prior studies' results all fall within our model's ellipse range.":
        "先前研究的结果均落在本模型椭圆范围内。",
    # Slide 16 / 19 / 20 / 21
    "To address the lack of perception-based metrics, a skin impression prediction model was built. Pipeline: Stage 1 → chromatic coordinates, Stage 2 → scene-adaptive ellipse parameters, Stage 3 → analytic parameters and impression index.":
        "为解决缺乏基于感知的度量问题，构建了皮肤印象预测模型。流程：阶段1 → 色度坐标，阶段2 → 场景自适应椭圆参数，阶段3 → 解析参数与印象指数。",
    # Slide 17
    "Pearson r > 0.7 for all ethnicities.":
        "所有族裔的 Pearson r > 0.7。",
    "Cross-validation ΔE ≈ 2.59 — acceptable given ΔE=2 is a common threshold. Lower than or comparable to prior methods.":
        "交叉验证 ΔE ≈ 2.59——考虑到 ΔE=2 是常见阈值，结果可接受。低于或与先前方法相当。",
    "Scene adaptation significantly improves backlit scenes (9, 4, 11).":
        "场景自适应显著改善了逆光场景（9、4、11）。",
    "Lightness adaptation provides the largest improvement among all modeling decisions.":
        "明度自适应是所有建模决策中提升最大的。",
}
