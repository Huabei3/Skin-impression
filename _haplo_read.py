from pypdf import PdfReader
import os, io
pdf = r"D:\work\secondYearMaster\apply\cold email\emailed\Bruce Lu\The University of Western Australia _ Haplo.pdf"
outdir = r"D:\work\VIVOSkinExpe\deepskin\_pdf_extract"
os.makedirs(outdir, exist_ok=True)
r = PdfReader(pdf)
print("PAGES:", len(r.pages))
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
doc = pdfium.PdfDocument(pdf)
for i, page in enumerate(r.pages):
    t = (page.extract_text() or "").strip()
    print(f"\n########## PAGE {i+1} ##########")
    if t:
        print(t)
        continue
    bitmap = doc[i].render(scale=300/72)
    img = bitmap.to_pil().convert("RGB")
    p = os.path.join(outdir, f"haplo_p{i+1}.png")
    img.save(p)
    res, _ = ocr(p)
    if res:
        lines = [x[1] for x in res]
        # group by y coordinate roughly to keep reading order
        print("\n".join(lines))
    else:
        print("[OCR empty]")
