import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pypdf import PdfReader
import glob

files = sorted(glob.glob(r"d:\work\VIVOSkinExpe\thesis\documents\*.pdf"))
out = []
for i, path in enumerate(files):
    out.append("\n\n######################## FILE %d: %s ########################" % (i + 1, path.split("\\")[-1]))
    try:
        r = PdfReader(path)
        out.append("PAGES: %d" % len(r.pages))
        for j, p in enumerate(r.pages):
            out.append("\n----- page %d -----" % (j + 1))
            out.append(p.extract_text() or "")
    except Exception as e:
        out.append("ERROR: %s" % e)
dst = r"d:\work\VIVOSkinExpe\deepskin\_pdf_extract\thesis_review.txt"
with open(dst, "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("wrote", dst)
