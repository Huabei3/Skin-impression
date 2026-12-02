"""Download foundation model papers to foundation_model/ directory.
Ordered by recommended reading sequence (Week 1-3), then remaining §7 papers.
Filename: {idx:02d}_{sanitized_title}.pdf
"""
import os
import re
import time
import urllib.request
import ssl

ssl._create_default_https_context = ssl._create_unverified_context

OUT_DIR = r"D:\work\VIVOSkinExpe\deepskin\foundation_model"
os.makedirs(OUT_DIR, exist_ok=True)

# ── Paper list: (index, short_label, arxiv_id, fallback_url) ──
# idx 01-10 = recommended reading order; 11-26 = remaining §7 papers
PAPERS = [
    # ── Week 1: Concept Framework ──
    (1, "On the Opportunities and Risks of Foundation Models",
     "2108.07258", None),

    (2, "Learning Transferable Visual Models From Natural Language Supervision",
     "2103.00020", None),  # CLIP

    (3, "Blind Image Quality Assessment via Vision-Language Correspondence A Multitask Learning Perspective",
     "2303.14968", None),  # LIQE

    # ── Week 2: IQA + FM ──
    (4, "DINOv2 Learning Robust Visual Features without Supervision",
     "2304.07193", None),

    (5, "Q-Align Teaching LMMs for Visual Scoring via Discrete Text-Defined Levels",
     "2312.17090", None),

    (6, "Exploring CLIP for Assessing the Look and Feel of Images",
     "2207.12396", None),  # CLIP-IQA

    # ── Week 3: PEFT + Domain Adaptation ──
    (7, "LoRA Low-Rank Adaptation of Large Language Models",
     "2106.09685", None),

    (8, "Visual Prompt Tuning",
     "2203.12119", None),  # VPT

    (9, "Segment Anything in Medical Images",
     "2304.12306", None),  # MedSAM

    (10, "Human-Centric Foundation Models Perception Generation and Agentic Modeling",
     "2502.08556", None),

    # ── Remaining §7 papers ──
    (11, "Foundational Models Defining a New Era in Vision A Survey and Outlook",
     "2307.13721", None),

    (12, "A Comprehensive Survey on Pretrained Foundation Models A History from BERT to ChatGPT",
     "2302.09419", None),

    (13, "Masked Autoencoders Are Scalable Vision Learners",
     "2111.06377", None),  # MAE

    (14, "Segment Anything",
     "2304.02643", None),  # SAM

    (15, "An Image is Worth 16x16 Words Transformers for Image Recognition at Scale",
     "2010.11929", None),  # ViT

    (16, "AdaptFormer Adapting Vision Transformers for Scalable Visual Recognition",
     "2205.13535", None),

    (17, "QLoRA Efficient Finetuning of Quantized Language Models",
     "2305.14314", None),

    (18, "DoRA Weight-Decomposed Low-Rank Adaptation",
     "2402.09353", None),

    # No arxiv found for this CVPR 2024 paper; use CVF Open Access
    (19, "Boosting Image Quality Assessment through Efficient Transformer Adaptation with Local Feature Enhancement",
     None,
     "https://openaccess.thecvf.com/content/CVPR2024/papers/Xu_Boosting_Image_Quality_Assessment_through_Efficient_Transformer_Adaptation_with_Local_CVPR_2024_paper.pdf"),

    (20, "ARNIQA Learning Distortion Manifold for Image Quality Assessment",
     "2310.14918", None),

    (21, "A Comprehensive Survey on Image Quality Assessment Insights Analysis and Future Outlook",
     "2502.08540", None),

    (22, "BLIP-2 Bootstrapping Language-Image Pre-training with Frozen Image Encoders and Large Language Models",
     "2301.12597", None),

    (23, "Visual Instruction Tuning",
     "2304.08485", None),  # LLaVA

    (24, "InternVL Scaling up Vision Foundation Models and Aligning for Generic Visual-Linguistic Tasks",
     "2312.14238", None),

    (25, "Medical SAM Adapter Adapting Segment Anything Model for Medical Image Segmentation",
     "2304.12620", None),

    (26, "AM-RADIO Agglomerative Vision Foundation Model Reduce All Domains Into One",
     "2312.06709", None),  # RADIO (actual arxiv title)
]


def sanitize_name(s):
    """Remove characters illegal in Windows filenames."""
    s = re.sub(r'[<>:"/\\|?*]', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def download(url, outpath):
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/120.0.0.0 Safari/537.36'
        })
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
        if len(data) < 10_000:
            print(f"   WARNING: only {len(data)} bytes -- likely not a valid PDF")
        with open(outpath, 'wb') as f:
            f.write(data)
        return True, len(data)
    except Exception as e:
        return False, str(e)


def main():
    success = 0
    fail = 0
    skipped = 0

    for idx, label, arxiv_id, fallback_url in PAPERS:
        fname = sanitize_name(f"{idx:02d}_{label}")
        outpath = os.path.join(OUT_DIR, fname + ".pdf")

        if os.path.exists(outpath):
            sz = os.path.getsize(outpath)
            if sz > 50_000:
                print(f"[{idx:02d}/26] SKIP (exists, {sz//1024}KB): {label[:60]}...")
                skipped += 1
                continue
            else:
                print(f"[{idx:02d}/26] RE-DL (small file): {label[:60]}...")

        # Determine URL
        if arxiv_id:
            url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        elif fallback_url:
            url = fallback_url
        else:
            print(f"[{idx:02d}/26] SKIP (no URL): {label[:60]}...")
            skipped += 1
            continue

        print(f"[{idx:02d}/26] DOWNLOAD: {label[:60]}...")
        print(f"         URL: {url}")

        ok, result = download(url, outpath)
        if ok:
            sz_kb = result // 1024
            print(f"         [OK] ({sz_kb} KB) -> {fname}.pdf")
            success += 1
        else:
            print(f"         [FAIL] {result}")
            # Try fallback once with a different domain
            if arxiv_id:
                url2 = f"https://export.arxiv.org/pdf/{arxiv_id}.pdf"
                print(f"         retrying: {url2}")
                ok2, result2 = download(url2, outpath)
                if ok2:
                    sz_kb = result2 // 1024
                    print(f"         [OK] on retry ({sz_kb} KB)")
                    success += 1
                else:
                    fail += 1
            else:
                fail += 1

        time.sleep(1.5)  # Be polite to arxiv

    print("\n" + "=" * 60)
    print(f"Done! success={success}  fail={fail}  skipped={skipped}  "
          f"total={success+fail+skipped}")
    print(f"Output directory: {OUT_DIR}")

    # List files
    files = sorted([f for f in os.listdir(OUT_DIR) if f.endswith('.pdf')])
    print(f"\nFiles in directory ({len(files)}):")
    for f in files:
        sz_kb = os.path.getsize(os.path.join(OUT_DIR, f)) // 1024
        print(f"  {f}  ({sz_kb} KB)")


if __name__ == "__main__":
    main()
