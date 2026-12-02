# -*- coding: utf-8 -*-
"""Resolve PDF URLs for the 37 papers via OpenAlex, with backoff + resume."""
import difflib
import json
import os
import re
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MAIL = "kenzie.rayson@gmail.com"
DB = '_rayson_oa.json'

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


def fetch(url, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={'User-Agent': UA + ' mailto:' + MAIL,
                              'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode('utf-8', 'ignore'))
        except Exception as e:
            last = e
            time.sleep(4 + 4 * i)
    raise last


def oa_query(title):
    """Try title.search filter first, then free-text search."""
    for q in ('https://api.openalex.org/works?filter=title.search:%s&per-page=8&mailto=%s',
              'https://api.openalex.org/works?search=%s&per-page=8&mailto=%s'):
        url = q % (urllib.parse.quote(title), MAIL)
        data = fetch(url)
        if data.get('results'):
            return data
        time.sleep(1.5)
    return {'results': []}


def pdf_candidates(w):
    urls = []
    locs = [w.get('best_oa_location'), w.get('primary_location')] + (w.get('locations') or [])
    for loc in locs:
        if not loc:
            continue
        for u in (loc.get('pdf_url'), loc.get('landing_page_url')):
            if not u:
                continue
            m = re.search(r'arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5})', u)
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
    if os.path.exists(DB):
        result = json.load(open(DB, encoding='utf-8'))
    for grp, num, title in PAPERS:
        key = '%s%02d' % (grp, num)
        if result.get(key, {}).get('cands'):
            print('skip %s (cached)' % key)
            continue
        try:
            data = oa_query(title)
        except Exception as e:
            print('%s  ERR %r' % (key, e))
            continue
        rows = []
        for w in data.get('results', []):
            wt = w.get('title') or ''
            rows.append({
                'title': wt,
                'sim': round(difflib.SequenceMatcher(None, norm(wt), norm(title)).ratio(), 3),
                'doi': w.get('doi'),
                'year': w.get('publication_year'),
                'venue': ((w.get('primary_location') or {}).get('source') or {}).get('display_name'),
                'pdfs': pdf_candidates(w),
            })
        rows.sort(key=lambda r: -r['sim'])
        result[key] = {'title': title, 'cands': rows}
        print('=== %s | %s' % (key, title))
        for r in rows[:3]:
            print('    sim=%.2f (%s) %s | %s' % (r['sim'], r['year'], r['title'][:70], r['venue']))
            for p in r['pdfs'][:4]:
                print('         -> %s' % p)
        if not rows:
            print('    -- none --')
        json.dump(result, open(DB, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        time.sleep(2.0)
    print('\ndone, saved %s' % DB)
