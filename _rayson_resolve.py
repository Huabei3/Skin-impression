# -*- coding: utf-8 -*-
"""Step 1: resolve PDF URLs for the 37 papers (A/B/C) via arXiv title search."""
import json
import re
import time
import urllib.parse
import urllib.request

# NOTE: export.arxiv.org returns 406 for browser-like UA; use curl UA / https.
UA = 'curl/8.4.0'

PAPERS = [
    ("A", 1, "Steering Diffusion Models via Color-Activating Noise Patches for Controllable Image Synthesis"),
    ("A", 2, "GenColor: Generative and Expressive Color Enhancement with Pixel-Perfect Texture Preservation"),
    ("A", 3, "Language-based Photo Color Adjustment for Graphic Designs"),
    ("A", 4, "Neural Preset for Color Style Transfer"),
    ("A", 5, "Learning Image Harmonization in the Linear Color Space"),
    ("A", 6, "Color Shift Estimation-and-Correction for Image Enhancement"),
    ("A", 7, "VODiff: Controlling Object Visibility Order in Text-to-Image Generation"),
    ("A", 8, "Control Color: Multimodal Diffusion-based Interactive Image Colorization"),
    ("A", 9, "Exploring Palette based Color Guidance in Diffusion Models"),
    ("A", 10, "Palette Aligned Image Diffusion"),
    ("A", 11, "Adding Conditional Control to Text-to-Image Diffusion Models"),
    ("A", 12, "Palette: Image-to-Image Diffusion Models"),
    ("A", 13, "DDColor: Towards Photo-Realistic Image Colorization via Dual Decoders"),
    ("A", 14, "Controllable Generation with Text-to-Image Diffusion Models: A Survey"),
    ("A", 15, "T2I-Adapter: Learning Adapters to Dig out More Controllable Ability for Text-to-Image Diffusion Models"),
    ("B", 1, "Personalized Preference Fine-tuning of Diffusion Models"),
    ("B", 2, "Personalized Image Editing in Text-to-Image Diffusion Models"),
    ("B", 3, "ImageReward: Learning and Evaluating Human Preferences for Text-to-Image Generation"),
    ("B", 4, "Pick-a-Pic: An Open Dataset of User Preferences for Text-to-Image Generation"),
    ("B", 5, "Diffusion Model Alignment Using Direct Preference Optimization"),
    ("B", 6, "Personalized Image Aesthetics Assessment with Rich Attributes"),
    ("B", 7, "Consensus and Subjectivity of Skin Tone Annotation for ML Fairness"),
    ("B", 8, "A Framework for Portrait Stylization with Skin-Tone Awareness and Nudity Identification"),
    ("B", 9, "Human Preference Score v2: A Solid Benchmark for Evaluating Human Preferences of Text-to-Image Synthesis"),
    ("B", 10, "InstructPix2Pix: Learning to Follow Image Editing Instructions"),
    ("B", 11, "Prompt-to-Prompt Image Editing with Cross-Attention Control"),
    ("B", 12, "Null-text Inversion for Editing Real Images using Guided Diffusion Models"),
    ("C", 1, "LuSh-NeRF: Lighting up and Sharpening NeRFs for Low-light Scenes"),
    ("C", 2, "Diff-Plugin: Revitalizing Details for Diffusion-based Low-level Tasks"),
    ("C", 3, "SeHDR: Single-Exposure HDR Scene Reconstruction via 3D Gaussian Bracketing"),
    ("C", 4, "R3eVision: A Survey on Robust Rendering, Restoration, and Enhancement for 3D Low-Level Vision"),
    ("C", 5, "Gaussian in the Wild: 3D Gaussian Splatting for Unconstrained Image Collections"),
    ("C", 6, "WildGaussians: 3D Gaussian Splatting in the Wild"),
    ("C", 7, "RustNeRF: Robust Neural Radiance Field with Low-Quality Images"),
    ("C", 8, "TurboGS: Accelerating 3D Gaussian Splatting via Error-Guided Sparse Pixel Sampling and Optimization"),
    ("C", 9, "MAGE: Single Image to Material-Aware 3D via the Multi-View G-Buffer Estimation Model"),
    ("C", 10, "A Hyperspectral Space of Skin Tones for Inverse Rendering of Biophysical Skin Properties"),
]


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


def ax_query(q):
    url = ("http://export.arxiv.org/api/query?search_query=%s&max_results=8"
           % urllib.parse.quote(q))
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8', 'ignore')


def parse_entries(xml):
    out = []
    for blk in re.findall(r'<entry>(.*?)</entry>', xml, re.S):
        aid = re.search(r'<id>http://arxiv\.org/abs/([^<]+)</id>', blk)
        ti = re.search(r'<title>(.*?)</title>', blk, re.S)
        co = re.search(r'<arxiv:comment[^>]*>(.*?)</arxiv:comment>', blk, re.S)
        if aid and ti:
            out.append({
                'id': aid.group(1).strip(),
                'title': re.sub(r'\s+', ' ', ti.group(1)).strip(),
                'comment': re.sub(r'\s+', ' ', co.group(1)).strip() if co else '',
            })
    return out


if __name__ == '__main__':
    result = {}
    for grp, num, title in PAPERS:
        key = '%s%02d' % (grp, num)
        cands = []
        for q in ('ti:"%s"' % title, 'ti:"%s"' % title[:70], 'all:"%s"' % title):
            try:
                cands = parse_entries(ax_query(q))
            except Exception as e:
                print('%s  QUERY ERR %r' % (key, e))
                cands = []
            if cands:
                break
            time.sleep(3)
        result[key] = {'title': title, 'cands': cands}
        print('=== %s | %s' % (key, title))
        for c in cands[:4]:
            hit = 'EXACT' if norm(c['title']) == norm(title) else '     '
            print('    %s %-20s %s' % (hit, c['id'], c['title'][:100]))
        if not cands:
            print('    -- no arxiv result --')
        time.sleep(3)
    with open('_rayson_arxiv.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print('\nsaved _rayson_arxiv.json')
