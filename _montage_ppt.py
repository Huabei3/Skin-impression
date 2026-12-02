# -*- coding: utf-8 -*-
"""
把 rendered_python(before) 与 rendered_2max(after/toMax) 拼成 PPT 报告用大图。
男女各一张：4 行(模特 02/05/07/09) x 3 列(hd65/ld65/rs05)，
每个格子 = before | after 左右拼接。
"""
import os
import glob
from PIL import Image, ImageDraw, ImageFont

# ---------- 配置 ----------
BASE_RP = r'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli\rendered_python'
BASE_TM = r'D:\work\VIVOSkinExpe\toMax\rendered_2max'
OUT_DIR = r'D:\work\VIVOSkinExpe\deepskin\results\ppt_compare'

MODELS = ['02', '05', '07', '09']          # 4 个模特
SCENES = ['hd65', 'ld65', 'rs05']          # 每模特 3 个场景(2 lab + 1 实景)
GENDERS = ['f', 'm']

IMG_W, IMG_H = 450, 600        # 单张图缩放后的尺寸(3:4)
DIV = 4                        # before/after 之间的白色分隔线宽
CAP_H = 34                     # 每个格子下方说明文字高度
GAP = 14                       # 格子之间间距
HEADER_H = 46                  # 顶部标题条高度
RS05_VARIANT = 0               # rs05 有 2 个光照变体, 0=第1个, 1=第2个

FONT_PATH = r'C:\Windows\Fonts\arial.ttf'
FONT_CAP = 22
FONT_HEAD = 28


def _font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def find_before(gender, model, scene):
    """rendered_python 里的 before 图"""
    if scene in ('hd65', 'ld65'):
        pat = os.path.join(BASE_RP, 'phase2', 'i', f'{gender}{model}i', f'{scene.upper()}_33*.jpg')
    else:  # rs05
        pat = os.path.join(BASE_RP, 'rs', f'{gender}{model}r', f'{scene}_33*.jpg')
    files = sorted(glob.glob(pat))
    if not files:
        raise FileNotFoundError(f'before 缺失: {pat}')
    if scene == 'rs05' and len(files) > 1:
        return files[RS05_VARIANT]
    return files[0]


def find_after(gender, model, scene):
    """rendered_2max 里的 after 图"""
    if scene in ('hd65', 'ld65'):
        path = os.path.join(BASE_TM, f'{gender}{model}i', f'{gender}{model}i{scene}_33.jpg')
    else:  # rs05
        path = os.path.join(BASE_TM, f'{gender}{model}r', f'{gender}{model}r{scene}_33.jpg')
    if not os.path.exists(path):
        raise FileNotFoundError(f'after 缺失: {path}')
    return path


def build_montage(gender):
    pair_w = IMG_W * 2 + DIV
    cell_w = pair_w
    cell_h = IMG_H + CAP_H
    grid_w = cell_w * len(SCENES) + GAP * (len(SCENES) + 1)
    grid_h = HEADER_H + GAP + cell_h * len(MODELS) + GAP * (len(MODELS) + 1)

    canvas = Image.new('RGB', (grid_w, grid_h), 'white')
    draw = ImageDraw.Draw(canvas)

    # 顶部标题
    title = f'{gender.upper()}  (before: rendered_python  |  after: rendered_2max)'
    f_head = _font(FONT_HEAD)
    tw = draw.textlength(title, font=f_head)
    draw.text(((grid_w - tw) / 2, (HEADER_H - FONT_HEAD) / 2 - 4), title, fill=(0, 0, 0), font=f_head)

    f_cap = _font(FONT_CAP)

    for ri, model in enumerate(MODELS):
        for ci, scene in enumerate(SCENES):
            before = Image.open(find_before(gender, model, scene)).convert('RGB').resize((IMG_W, IMG_H), Image.LANCZOS)
            after = Image.open(find_after(gender, model, scene)).convert('RGB').resize((IMG_W, IMG_H), Image.LANCZOS)

            pair = Image.new('RGB', (pair_w, IMG_H), 'white')
            pair.paste(before, (0, 0))
            pair.paste(after, (IMG_W + DIV, 0))

            x = GAP + ci * (cell_w + GAP)
            y = HEADER_H + GAP + ri * (cell_h + GAP)
            canvas.paste(pair, (x, y))

            caption = f'{gender}{model} - {scene.upper()}'
            cw = draw.textlength(caption, font=f_cap)
            draw.text((x + (cell_w - cw) / 2, y + IMG_H + (CAP_H - FONT_CAP) / 2),
                      caption, fill=(60, 60, 60), font=f_cap)

    return canvas


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for gender in GENDERS:
        canvas = build_montage(gender)
        out = os.path.join(OUT_DIR, f'montage_{"female" if gender == "f" else "male"}.png')
        canvas.save(out)
        print(f'saved: {out}  ({canvas.width}x{canvas.height})')


if __name__ == '__main__':
    main()
