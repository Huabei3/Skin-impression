# -*- coding: utf-8 -*-
"""C10 round 2: EPFL infoscience / GitHub BioSkin / digital.csic.es"""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rayson_collect import fetch, DEST  # noqa

print('--- EPFL infoscience ---', flush=True)
for u in ['https://infoscience.epfl.ch/record/304799',
          'https://infoscience.epfl.ch/record/304799/files/paper1063.pdf']:
    try:
        h = fetch(u)
        print('%s len=%d' % (u, len(h)), flush=True)
        for m in re.finditer(r'href="([^"]+)"', h):
            if re.search(r'\.pdf|/files/|download', m.group(1), re.I):
                print('    ', m.group(1), flush=True)
    except Exception as e:
        print('%s ERR %r' % (u, e), flush=True)
    time.sleep(2)

print('\n--- github facebookresearch/BioSkin ---', flush=True)
for u in ['https://raw.githubusercontent.com/facebookresearch/BioSkin/main/README.md',
          'https://raw.githubusercontent.com/facebookresearch/BioSkin/master/README.md']:
    try:
        t = fetch(u)
        print('%s len=%d' % (u, len(t)), flush=True)
        for m in re.finditer(r'https?://[^\s)\]"\']+', t):
            if re.search(r'pdf|arxiv|cgf|dl\.acm|doi', m.group(0), re.I):
                print('    ', m.group(0), flush=True)
        break
    except Exception as e:
        print('%s ERR %r' % (u, e), flush=True)
    time.sleep(2)
