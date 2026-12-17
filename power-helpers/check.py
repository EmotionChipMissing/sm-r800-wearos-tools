"""Apply and reverse the source patches in a private scratch directory on the PC."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parent
REV = '0f865fa6adf01f85d8a5d18ccb8748441c0bb317'
BASE = {
    'dockrot.sh': 'd822c295bba11ef20659240e7d0e56f2d83f48a7975fac06588996d474211413',
    'android-helper.sh': '323690a949c2985fe0b3a715a8881c5a03a99720f83bd34ac5a3d7de33fd8c96',
}
PATCHES = [
    ('dock-rotation.patch','dockrot.sh','744b210bda171b97ac0cd60d44bd95e91e8c2717c5baf7327bafa084a6953394'),
    ('quiet-watchdog.patch','android-helper.sh','3458595a9fca147b23017c4f6b417648ea145aa4a513f8e1040da154fe1a7e5d'),
    ('counter-prototype.patch','android-helper.sh','acfa78a7dee7c115e4c65018769e110736ac2aeb102e260623f61fa322d862d7'),
]


def verify(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Unexpected helper contents. Check the upstream revision and line endings.')


def check(src, shell):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        payload = base / 'payload'
        payload.mkdir()
        for name, digest in BASE.items():
            body = sp.check_output(['git', '-C', src, 'show', REV+':payload/'+name])
            verify(body, digest)
            (payload/name).write_bytes(body)
        for patch, name, digest in PATCHES:
            sp.run(['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error', ROOT/patch],
                   cwd=base, check=True)
            data = (payload/name).read_bytes()
            verify(data, digest)
            if shell:
                sp.run([shell, '-n'], input=data, cwd=base, check=True)
            print('Checked', patch)
        for patch, _, _ in reversed(PATCHES):
            sp.run(['git', '-c', 'core.autocrlf=false', 'apply', '-R', ROOT/patch],
                   cwd=base, check=True)
        for name, digest in BASE.items():
            verify((payload/name).read_bytes(), digest)
    print('Original hashes restored. Shell syntax check', 'passed' if shell else 'skipped (no sh)')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Local Depth118 checkout containing '+REV)
    parser.add_argument('--shell', default=shutil.which('sh'), help='Path to sh for syntax checks')
    args = parser.parse_args()
    check(args.source.resolve(), args.shell)
