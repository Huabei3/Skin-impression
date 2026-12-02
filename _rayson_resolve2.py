# -*- coding: utf-8 -*-
"""Resolve PDF URLs for the 37 papers via OpenAlex (arXiv API is 406-blocked)."""
import difflib
import json
import re
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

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
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def oa_search(title):
    url = ("https://api.openalex.org/works?search=%s&per-page=5&mailto=kenzie@zju.edu.cn"
           % urllib.parse.quote(title))
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8', 'ignore'))


def pdf_candidates(w):
    urls = []
    for loc in ([w.get('best_oa_location')] + (w.get('locations') or [])
                + [w.get('primary_location')]):
        if not loc:
            continue
        for k in ('pdf_url', 'landing_page_url'):
            u = loc.get(k)
            if not u:
                continue
            m = re.search(r'arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5})(v\d+)?', u)
            if m:
                urls.append('https://arxiv.org/pdf/%s' % m.group(1))
            elif u.lower().endswith('.pdf'):
                urls.append(u)
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


if __name__ == '__main__':
    result = {}
    for grp, num, title in PAPERS:
        key = '%s%02d' % (grp, num)
        try:
            data = oa_search(title)
        except Exception as e:
            print('%s  ERR %r' % (key, e))
            result[key] = {'title': title, 'cands': []}
            time.sleep(1)
            continue
        rows = []
        for w in data.get('results', [])[:5]:
            wt = w.get('title') or ''
            sim = difflib.SequenceMatcher(None, norm(wt), norm(title)).ratio()
            rows.append({
                'title': wt,
                'sim': round(sim, 3),
                'doi': w.get('doi'),
                'year': w.get('publication_year'),
                'venue': ((w.get('primary_location') or {}).get('source') or {}).get('display_name'),
                'pdfs': pdf_candidates(w),
            })
        rows.sort(key=lambda r: -r['sim'])
        result[key] = {'title': title, 'cands': rows}
        print('=== %s | %s' % (key, title))
        for r in rows[:2]:
            print('    sim=%.2f %s (%s) %s' % (r['sim'], r['title'][:78], r['year'], r['venue']))
            for p in r['pdfs'][:4]:
                print('         -> %s' % p)
        if not rows:
            print('    -- no openalex result --')
        time.sleep(0.6)
    with open('_rayson_oa.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print('\nsaved _rayson_oa.json')
