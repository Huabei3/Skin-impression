from pypdf import PdfReader
import os
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR

files = [
    r"D:\work\secondYearMaster\apply\cold email\emailed\Bruce Lu\screenshot\Dashboard _ The University of Western Australia.pdf",
]
outdir = r"D:\work\VIVOSkinExpe\deepskin\_pdf_extract"
os.makedirs(outdir, exist_ok=True)
ocr = RapidOCR()

for idx, pdf in enumerate(files):
    r = PdfReader(pdf)
    print(f"\n========== FILE {idx+1}: {os.path.basename(pdf)} | PAGES: {len(r.pages)} ==========")
    doc = pdfium.PdfDocument(pdf)
    for i, page in enumerate(r.pages):
        t = (page.extract_text() or "").strip()
        print(f"\n---------- PAGE {i+1} ----------")
        if t:
            print(t)
            continue
        img = doc[i].render(scale=300/72).to_pil().convert("RGB")
        p = os.path.join(outdir, f"dash_p{i+1}.png")
        img.save(p)
        res, _ = ocr(p)
        if res:
            boxes = sorted(res, key=lambda x: (round((x[0][0][1] + x[0][2][1]) / 2 / 25), x[0][0][0]))
            print("\n".join(x[1] for x in boxes))
        else:
            print("[OCR empty]")
