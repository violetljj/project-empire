"""Hearthford patterns: refit against original topology and clip lengths, never our own output."""
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

BASE = 'a8416de9658b09254bbff369a2e6261e95704ca5'
REPO = Path(__file__).resolve().parents[4]
STAGE = Path(os.environ.get('EMPIRE_HEARTHFORD_STAGE') or REPO / 'tmp/saint/candidate').resolve()
PATTERNS = {
    'v2_villager_west_europe': '43a7a852bd9e7c5c9d6f03ed56c16a49a4db68f910d85ac1ca3ef0509aaa9e9d',
    'v2_knight_west_europe': '3695785044d9f09506c564f4e7a047f7f41b32b87d9b9cb8545361ce6fbccfcc',
}


@lru_cache
def original(key):
    """Return a matched unconverted model and VAT descriptor, used only by the baker."""
    expected = PATTERNS[key]
    # A released mesh may share a filename, but not binding indices, with the old one.
    def read(name):
        return subprocess.check_output(
            ['git', 'show', f'{BASE}:packages/assets-gen/blender/v2/authoring/desktop/{name}'],
            cwd=REPO,
        )

    mesh = read(f'{key}.glb')
    clips = json.loads(read(f'vat/{key}/vat.json'))
    if sha256(mesh).hexdigest() != expected or clips['sourceSha256'] != expected:
        raise ValueError(f'{key}: unexpected model or animation pattern at {BASE}')
    file = STAGE / 'patterns' / (key + '.glb')
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(mesh)
    return file, clips
