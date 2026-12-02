# -*- coding: utf-8 -*-
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
p = r"D:\work\secondYearMaster\apply\cold email\slides\meeting+slides8.3Artusi_中文版.pptx"
print("exists:", os.path.exists(p))
if os.path.exists(p):
    print("size MB:", round(os.path.getsize(p) / 1024 / 1024, 2))
