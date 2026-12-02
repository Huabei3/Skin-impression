# -*- coding: utf-8 -*-
"""拼图 + 右下角自适应颜色标注 (a)(b)(c)..."""
import os, re, glob
from PIL import Image, ImageDraw, ImageFont, ImageStat

SRC = r"D:\work\VIVOSkinExpe\thesis\paper\figures\former_exp"
OUT = os.path.join(SRC, "former_exp_merged.png")
COLS, GAP, MARGIN = 2, 24, 0
TARGET_W = None           # None = 取最大原始宽度
LABEL_RATIO, PAD_RATIO = 0.040, 0.012
SAMPLE_PAD, DARK_TH = 8, 128
FONTS = [r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def nkey(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", os.path.basename(p))]


def load(path):
    im = Image.open(path)
    if im.mode != "RGB":
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        im = bg.convert("RGB")
    return im


def main():
    files = [f for f in sorted(glob.glob(os.path.join(SRC, "*.png")), key=nkey)
             if not os.path.basename(f).startswith("former_exp_merged")]
    assert files, "没有找到 png"
    imgs = [load(f) for f in files]
    W = TARGET_W or max(i.width for i in imgs)

    panels = [im.resize((W, round(im.height * W / im.width)), Image.LANCZOS) for im in imgs]
    font = ImageFont.truetype(next(f for f in FONTS if os.path.exists(f)), max(12, round(W * LABEL_RATIO)))
    pad = max(4, round(W * PAD_RATIO))

    for i, p in enumerate(panels):
        label = "(%s)" % chr(97 + i)
        d = ImageDraw.Draw(p)
        l, t, r, b = d.textbbox((0, 0), label, font=font)
        x1, y1 = p.width - pad - (r - l), p.height - pad - (b - t)
        box = (max(0, x1 - SAMPLE_PAD), max(0, y1 - SAMPLE_PAD),
               min(p.width, x1 + r - l + SAMPLE_PAD), min(p.height, y1 + b - t + SAMPLE_PAD))
        lum = ImageStat.Stat(p.convert("L").crop(box)).mean[0]
        color = (255, 255, 255) if lum < DARK_TH else (0, 0, 0)
        d.text((x1 - l, y1 - t), label, font=font, fill=color)
        print("%s -> %s  面板 %dx%d  采样亮度 %.1f  字色 %s"
              % (os.path.basename(files[i]), label, p.width, p.height,
                 lum, "白" if color[0] == 255 else "黑"))

    rows = [panels[i:i + COLS] for i in range(0, len(panels), COLS)]
    cw = MARGIN * 2 + COLS * W + (COLS - 1) * GAP
    rh = [max(x.height for x in row) for row in rows]
    ch = MARGIN * 2 + sum(rh) + (len(rows) - 1) * GAP

    canvas = Image.new("RGB", (cw, ch), (255, 255, 255))
    y = MARGIN
    for row, h in zip(rows, rh):
        x = MARGIN
        for p in row:
            canvas.paste(p, (x, y + (h - p.height) // 2))
            x += W + GAP
        y += h + GAP
    canvas.save(OUT, dpi=(300, 300))
    print("输出: %s  %dx%d" % (OUT, cw, ch))


if __name__ == "__main__":
    main()
