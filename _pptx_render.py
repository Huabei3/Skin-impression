# -*- coding: utf-8 -*-
"""用 PowerPoint COM 导出 PPT 所有页为 PNG（视觉 QA 用）"""
import os, sys
import win32com.client

SRC = r"D:\work\secondYearMaster\apply\cold email\slides\meeting+slides8.3Artusi_中文版.pptx"
OUT = r"d:\work\VIVOSkinExpe\deepskin\_qa_render"

def main():
    os.makedirs(OUT, exist_ok=True)
    app = win32com.client.Dispatch("PowerPoint.Application")
    pres = app.Presentations.Open(SRC, WithWindow=False)
    try:
        total = len(pres.Slides)
        print("slides:", total)
        for i in range(1, total + 1):
            slide = pres.Slides(i)
            out_path = os.path.join(OUT, "slide_%02d.png" % i)
            slide.Export(out_path, "PNG", 1280, 720)
        print("export done ->", OUT)
    finally:
        pres.Close()
        app.Quit()

if __name__ == "__main__":
    main()
