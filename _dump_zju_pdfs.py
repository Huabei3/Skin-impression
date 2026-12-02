import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pypdf import PdfReader

files = [
    r"d:\work\VIVOSkinExpe\deepskin\_pdf_extract\zju_cs_2024.pdf",
    r"d:\work\VIVOSkinExpe\deepskin\_pdf_extract\zju_grs_2021.pdf",
]
for path in files:
    out = []
    try:
        r = PdfReader(path)
        out.append("PAGES: %d" % len(r.pages))
        for j, p in enumerate(r.pages):
            t = (p.extract_text() or "").strip()
            if t:
                out.append("\n----- page %d -----" % (j + 1))
                out.append(t)
    except Exception as e:
        out.append("ERROR: %s" % e)
    dst = path.replace(".pdf", ".txt")
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("wrote", dst)
