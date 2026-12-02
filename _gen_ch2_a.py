# -*- coding: utf-8 -*-
"""简化版第二章 - 第一部分：创建文档并写入 2.1~2.4"""
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

OUT = r"D:\work\VIVOSkinExpe\thesis\paper\第2章_相关背景知识_简化版.docx"

doc = Document()
normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def _set(run, cn="宋体", size=12, bold=False, color=None):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), cn)
    if color:
        run.font.color.rgb = color


def title(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    _set(run, "黑体", 16, True)
    p.paragraph_format.space_after = Pt(12)
    return p


def h1(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    _set(run, "黑体", 14, True)
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    return p


def h2(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    _set(run, "黑体", 12, True)
    p.paragraph_format.space_before = Pt(8)
    return p


def body(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    _set(run, "宋体", 12)
    p.paragraph_format.first_line_indent = Pt(24)
    p.paragraph_format.line_spacing = 1.5
    return p


def note(text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    _set(run, "楷体", 10.5, color=RGBColor(0xB0, 0x00, 0x00))
    p.paragraph_format.line_spacing = 1.3
    return p


def make_table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    for i, h in enumerate(headers):
        run = t.rows[0].cells[i].paragraphs[0].add_run(h)
        _set(run, "黑体", 10.5, True)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            run = cells[i].paragraphs[0].add_run(v)
            _set(run, "宋体", 10.5)
    return t


# ================= 正文 =================
title("第2章 相关背景知识（简化版）")

note("【修改说明】本简化版依据外审意见“第2部分相关背景知识介绍站论文篇幅较多，其中一些基本的知识建议可以省略”编写："
     "①人眼解剖、CIELUV、Monk量表/欧莱雅色卡、影像设备特性化推导、肤色椭球模型展开式推导、假设检验流程细节等基本知识大幅精简；"
     "②所有公式以红色【公式】占位符标注，编号沿用原文（式2-x），请粘贴原稿公式后删除占位符；"
     "③图表编号与原文一致，请对照原稿补图；④深度学习组件（2.7）因与第5章STIM-CNN直接相关予以保留。")

body("本章围绕本研究涉及的理论体系，介绍实验与建模所必需的色度学、心理物理学与统计学基础知识。"
     "鉴于颜色视觉生理机制、各类颜色空间与统计工具均为公开的教科书级内容，本章仅保留与本研究的实验设计、"
     "数据处理及模型构建直接相关的核心概念与结论，详细推导不再展开。")

# ---------- 2.1 ----------
h1("2.1 颜色与视觉")
h2("2.1.1 颜色视觉的生理基础")
body("普通人眼可感知的可见光谱约为380～730 nm，对应从紫到红的连续频段。颜色视觉的生理基础是人眼视网膜上的三类视锥细胞，"
     "它们分别对短波（S）、中波（M）、长波（L）光线选择性响应，三种响应组合形成色觉；视杆细胞专司暗视觉，不具备颜色感知能力。"
     "这一三通道响应机制是后续CIE颜色空间建模的直接生理依据。")

h2("2.1.2 颜色感知属性")
body("感知色可通过色调、明度（或亮度）以及彩度（或饱和度、视彩度）等属性描述[51]，各属性定义如表2-1所示。"
     "本文后续实验使用的明度L*、彩度C*ab、色相角hab等色度学参数均建立在CIELAB颜色空间上（见2.2.3），与表中通用感知属性一一对应。")
make_table(
    ["属性", "简义"],
    [
        ["色调", "某一区域看起来类似红、黄、绿、蓝之一，或类似其在颜色环中的相邻两两组合"],
        ["明度", "区域亮度与相似照明条件下呈白色或高透射性区域的亮度之比"],
        ["亮度", "区域看起来发出、透射或反射更多或更少的光"],
        ["视彩度", "区域感知颜色偏离无彩色的程度"],
        ["饱和度", "区域视彩度与该区域自身亮度的比值"],
        ["彩度", "区域视彩度与相似照明条件下呈无彩色或高透射性区域亮度之比"],
    ],
)
note("【表2-1】颜色感知属性名词表（对应原文“颜色感知属性相关常用名词解释”，长段文字定义已压缩为简表）。")

# ---------- 2.2 ----------
h1("2.2 CIE颜色空间")

h2("2.2.1 颜色匹配函数与CIEXYZ颜色空间")
body("人眼颜色感知本质上是三类视锥细胞受不同波长光刺激后的综合响应，可量化为三个数值，将颜色映射到三维欧几里得空间中的一点。"
     "为建立标准化的表达体系，国际照明委员会（CIE）于1931年提出CIEXYZ颜色空间：以X、Y、Z三个虚构分量构成线性变换系统，"
     "大致对应红、绿、蓝的感知；并定义“标准色度观察者”以统一视野差异（1931年2°与1964年10°两套体系）。"
     "对于给定光谱刺激，其三刺激值由颜色匹配函数在可见光波段积分得到：")
note("【公式】式(2-x)：X、Y、Z = ∫Φ(λ)·x̄(λ)/ȳ(λ)/z̄(λ)dλ（三刺激值积分公式，与原文一致，请粘贴原稿公式）。")
body("其中Y分量不仅描述色品，还被规定承载亮度信息。对非自发光物体，颜色刺激函数取决于物体的光谱反射率/透射率与光源光谱功率分布。")

h2("2.2.2 CIE xyY颜色空间与色度图")
body("XYZ空间三刺激值的相对比例不直观，不利于二维可视化色度分布。为此CIE通过归一化投影定义xyY空间：")
note("【公式】式(2-x)：x = X/(X+Y+Z)，y = Y/(X+Y+Z)，亮度Y单独保留（色度坐标归一化公式，请粘贴原稿公式）。")
body("xyY实现亮度与色品解耦，代价是失去XYZ的线性可加性，因此色差计算不在xyY中完成，而在CIELAB等均匀颜色空间中进行（见2.2.3）。")

h2("2.2.3 CIELAB颜色空间与CIEDE2000色差公式")
body("为建立欧氏距离与感知差异尽可能一致的均匀颜色空间，CIE提出CIELAB空间[52]，由XYZ三刺激值经非线性变换得到：")
note("【公式】式(2-x)：L*=116·f(Y/Yn)−16，a*=500·[f(X/Xn)−f(Y/Yn)]，b*=200·[f(Y/Yn)−f(Z/Zn)]，"
     "其中f(t)分段定义（CIELAB定义公式，请粘贴原稿公式）。")
body("其中L*表示明度，a*、b*为色度坐标，分别对应红-绿与黄-蓝感知维度；由a*、b*可进一步计算彩度C*ab与色相角hab。"
     "CIELAB是当前应用最广泛的均匀颜色空间之一，本文的肤色坐标均在该空间中表示。"
     "尽管CIELAB被称为均匀空间，其色差感知仍存在不均匀性，CIE先后推出ΔE94与更精准的CIEDE2000色差公式[50]；"
     "CIEDE2000是目前公认最权威的色差公式，其值1为恰可察觉误差（JND），本文以此衡量肤色差异。"
     "此外，为适应不同观察条件下的颜色外观预测，CIE还建立了CIECAM02/CAM16等色貌模型体系，本文未采用，故不展开。")

h2("2.2.4 CIELUV颜色空间")
body("CIELUV是CIE于1976年与CIELAB同期推荐的另一种感知均匀颜色空间，其色度坐标直接导出自CIE 1976 UCS均匀色度图，"
     "在色度平面具有更好的加色混合线性特性，适用于光源色与自发光色的表征。本文实验以反射物体肤色为研究对象，未直接使用该空间，故不再赘述。")

# ---------- 2.3 ----------
h1("2.3 色适应变换")
body("色适应变换（CAT）是颜色科学中模拟人眼对不同光源色适应过程的数学变换，负责将一种光源下的三刺激值转换为另一光源下感知等效的“对应色”，"
     "用于解决同一物体在不同光源下呈现颜色差异的跨媒体一致性问题。其生理机制是视网膜L、M、S三种锥细胞对光的独立增益调节："
     "各通道仅做线性缩放而不改变光谱响应形状。CIE对CAT经历了从Von Kries、Bradford、CMCCAT2000到CAT02的逐步标准化，"
     "其中CAT16解决了CAT02的计算崩溃与黄-蓝/紫色偏差问题，精度持平、结构更稳定，是新一代工业首选。CAT通过三步完成变换：")
note("【公式】式(2-x)：①XYZ→锥体响应空间（M矩阵变换）；②色适应对角缩放（按白点比值缩放R、G、B）；"
     "③逆变换回XYZ空间。适应度D由环境因子F与适应场亮度LA计算。请粘贴原稿式(2-x)。")
body("本文使用CAT16将不同光源（场景）下采集的肤色坐标统一转换至D65参考白下进行比较与建模。"
     "需要说明的是，已有研究表明人眼颜色恒常性基于对整幅图像颜色统计的贝叶斯推断而非实际光源色度，"
     "但该问题并非本研究重点，本文仍使用真实光源积分得到的参考白参与变换。"
     "此外，在面部肤色语境下，光源变化时除色适应外还需考虑记忆色效应（如低压钠光下大脑对健康皮肤红色先验的悖论效应）[64]，"
     "这一现象提示肤色印象评估中光照条件的复杂性，也是本文采用受控光源实验的重要原因。")

# ---------- 2.4 ----------
h1("2.4 肤色椭球模型")

h2("2.4.1 肤色椭圆与椭球模型的由来")
body("以往研究发现，肤色像素的等概率分布轮廓通常接近椭圆形，采用椭圆（椭球）模型对肤色集群进行数学建模已成为肤色检测的常用方法[65, 66]，"
     "其思路与在感知均匀颜色空间中对人眼色差容限建模的做法具有相似性。本文选择CIELAB空间进行肤色建模，"
     "原因是该空间在肤色区域相对均匀、明度L*与色度a*、b*相互分离，且可与RGB空间有效转换。")

h2("2.4.2 椭圆（椭球）模型")
body("设训练集中肤色特征向量X的频次为f(X)，椭圆（椭球）边界模型可表示为Φ(X)=(X, Ψ, Λ)，其中Ψ为加权平均向量（模型中心），"
     "Λ为协方差矩阵，控制各主轴方向与长度。肤色分类判别规则为：待测颜色与模型的匹配程度小于预设阈值ρ则判为肤色，"
     "阈值ρ的提高扩大覆盖范围、提升正确识别率，但也会引入更多非肤色误检。该结构同样用于95%可感知喜好椭圆或椭球的建模，"
     "是本文肤色喜好中心与喜好椭球拟合的数学基础。")
body("椭圆模型展开式、解析参数与拟合参数的互化推导过程较长，与本文分析方法的原理理解无直接必要，已移至附录A。")
note("【附录A】原“椭圆肤色模型的展开式的推导”“椭球肤色模型的展开式的推导”两小节（约30段纯数学推导）整体移入附录A，"
     "正文仅保留上述结论性描述。请将原文推导内容剪切至附录并更新交叉引用。")

doc.save(OUT)
print("PART A saved ok")
