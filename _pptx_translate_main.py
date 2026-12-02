# -*- coding: utf-8 -*-
"""
主翻译脚本：将原英文 PPT 复制并翻译为中文版。
- 保留所有图片/图表/OLE 对象/布局
- 逐段落精确翻译（先 slide 级覆盖，再全局映射）
- 设置中文 east-asian 字体（微软雅黑）确保显示
- 未匹配文本输出到清单文件供检查
"""
import os, re
from copy import deepcopy
from pptx import Presentation
from pptx.oxml.ns import qn

SRC = r"D:\work\secondYearMaster\apply\cold email\slides\meeting+slides8.3Artusi.pptx"
DST = r"D:\work\secondYearMaster\apply\cold email\slides\meeting+slides8.3Artusi_中文版.pptx"
REPORT = r"d:\work\VIVOSkinExpe\deepskin\_pptx_untranslated.txt"
EA_FONT = "微软雅黑"

from _pptx_map_p1 import T1
from _pptx_map_p2 import T2
from _pptx_map_p2b import T2B
from _pptx_map_p3 import T3
from _pptx_map_p4 import T4
from _pptx_map_p5 import SLIDE_OVERRIDES, EXTRA, NOTES

GLOBAL = {}
for d in (T1, T2, T2B, T3, T4, EXTRA):
    GLOBAL.update(d)
# strip 所有 key，避免尾随空格不匹配
GLOBAL = {k.strip(): v for k, v in GLOBAL.items()}
# 无害项：专业名词/数据/公式编号，保留原样（key==value 避免误报）
HARMLESS = ["MobileNetV3", "ResNet50", "ViT-B/16", "+UV", "TOPIQ_NR_Face", "RMSE",
            "(4):", "(6):", "(7):", "0/5", "5/5", "STRESS (%)",
            "Intra", "Inter"]
GLOBAL.update({k: k for k in HARMLESS})


def set_ea_font(run, font=EA_FONT):
    """设置 run 的 east-asian 字体（不影响 latin 字体）。"""
    try:
        rPr = run._r.get_or_add_rPr()
        ea = rPr.find(qn('a:ea'))
        if ea is None:
            ea = rPr.makeelement(qn('a:ea'), {})
            rPr.append(ea)
        ea.set('typeface', font)
    except Exception:
        pass


def translate_para(para, slide_idx, untranslated):
    """翻译单个段落：拼接 runs→查表→整体替换到第一个 run，清空其余。"""
    full = "".join(r.text for r in para.runs)
    if not full.strip():
        return
    leading = full[: len(full) - len(full.lstrip())]
    key = full.strip()

    if key in SLIDE_OVERRIDES.get(slide_idx, {}):
        trans = SLIDE_OVERRIDES[slide_idx][key]
    elif key in GLOBAL:
        trans = GLOBAL[key]
    else:
        # 照度组合："High 3000K" → "高照度 3000K"
        m = re.fullmatch(r'(High|Mid|Low) (\d+K)', key)
        if m:
            lv = {"High": "高照度", "Mid": "中照度", "Low": "低照度"}[m.group(1)]
            trans = lv + " " + m.group(2)
        # 纯数字/符号/太短（<=2 字符）视为无需翻译
        elif len(key) <= 2 or re.fullmatch(r'[\d\.\-\s%µ]+', key):
            return
        else:
            untranslated.append("S%d: %r" % (slide_idx, full))
            return

    new_text = leading + trans
    runs = para.runs
    if not runs:
        return
    # 保留第一个 run 的格式，写入翻译文本
    runs[0].text = new_text
    set_ea_font(runs[0])
    for r in runs[1:]:
        r.text = ""


def translate_shape_text(shape, slide_idx, untranslated):
    """处理文本框或表格形状（含分组）。"""
    if shape.shape_type == 6:  # GROUP
        for sub in shape.shapes:
            translate_shape_text(sub, slide_idx, untranslated)
        return
    if shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                for para in cell.text_frame.paragraphs:
                    translate_para(para, slide_idx, untranslated)
        return
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            translate_para(para, slide_idx, untranslated)


def translate_notes(slide, slide_idx, untranslated):
    if not slide.has_notes_slide:
        return
    tf = slide.notes_slide.notes_text_frame
    for para in tf.paragraphs:
        full = "".join(r.text for r in para.runs)
        if not full.strip():
            continue
        key = full.strip()
        if key in NOTES:
            trans = NOTES[key]
            runs = para.runs
            if runs:
                runs[0].text = trans
                set_ea_font(runs[0])
                for r in runs[1:]:
                    r.text = ""
        else:
            # 已是中文的 notes 跳过；英文未匹配则记录
            if re.search(r'[A-Za-z]{3,}', full):
                untranslated.append("S%d NOTES: %r" % (slide_idx, full))


def main():
    prs = Presentation(SRC)
    untranslated = []
    for idx, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            translate_shape_text(shape, idx, untranslated)
        translate_notes(slide, idx, untranslated)
    prs.save(DST)

    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("未翻译文本清单（%d 条）:\n" % len(untranslated))
        for line in untranslated:
            f.write(line + "\n")
    print("saved:", DST)
    print("untranslated:", len(untranslated))


if __name__ == "__main__":
    main()
