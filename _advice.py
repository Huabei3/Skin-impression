import urllib.request, os
from pypdf import PdfReader
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR

url = "https://researchdegrees.uwa.edu.au/download/8a9f58bbba6e99f67c6709670a5d637efe33e0daa77dc5d318ec5ac4eb26545d/132847/Advice%20for%20International%20Scholarship%20Applicants%202027.pdf"
out = r"D:\work\VIVOSkinExpe\deepskin\_pdf_extract\Advice2027.pdf"
os.makedirs(os.path.dirname(out), exist_ok=True)
if not os.path.exists(out):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(out, "wb") as f:
        f.write(resp.read())
    print("downloaded", os.path.getsize(out), "bytes")
else:
    print("cached")

r = PdfReader(out)
print("PAGES:", len(r.pages))
doc = pdfium.PdfDocument(out)
ocr = RapidOCR()
for i, page in enumerate(r.pages):
    t = (page.extract_text() or "").strip()
    print(f"\n===== PAGE {i+1} =====")
    if t:
        print(t)
        continue
    img = doc[i].render(scale=300/72).to_pil().convert("RGB")
    p = os.path.join(os.path.dirname(out), "advice_p%d.png" % (i+1))
    img.save(p)
    res, _ = ocr(p)
    if res:
        boxes = sorted(res, key=lambda x: (round((x[0][0][1] + x[0][2][1]) / 2 / 25), x[0][0][0]))
        print("\n".join(x[1] for x in boxes))
    else:
        print("[OCR empty]")
