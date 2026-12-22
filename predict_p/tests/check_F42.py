"""Compare to the externally saved cloud source, not to the candidate itself."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',type=Path,default=Path('D:/work/Pub Plan/ICME/LOSO_audit_20261216'))
    audit = parser.parse_args().audit.resolve()
    if (audit/'baseline').resolve() == ROOT or not (audit/'sha256.json').is_file():
        raise ValueError('F42 requires an independent audit snapshot')
    subprocess.run([sys.executable,'-B',str(audit/'compare_off.py'),str(ROOT)],check=True)
    print('RESULT: PASS (model-only CPU comparison)')
