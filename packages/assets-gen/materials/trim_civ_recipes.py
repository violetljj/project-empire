"""Load the measured recipes for atlases added after the first two civilizations."""

import json
from pathlib import Path
from typing import NamedTuple


class Band(NamedTuple):
    id: str
    source: str
    height: float
    width: float
    depth: float
    sculpt: str
    motifs: int = 1
    tint: str | None = None
    accent: str | None = None


def load_atlas_recipes():
    root = Path(__file__).resolve().parent / "trims"
    atlases = {}
    ids = set()
    for path in sorted(root.glob("*/recipe.json")):
        bands = tuple(Band(**recipe) for recipe in json.loads(path.read_text(encoding="utf-8")))
        if len(bands) != 8:
            raise ValueError(f"{path.parent.name}: expected eight sculpted bands")
        for band in bands:
            if band.id in ids or min(band.width, band.height, band.depth, band.motifs) <= 0:
                raise ValueError(f"{path.parent.name}: invalid or duplicate band {band.id!r}")
            ids.add(band.id)
        atlases[path.parent.name] = bands
    return atlases


CIV_BANDS = load_atlas_recipes()
BANDS_BY_ID = {band.id: band for bands in CIV_BANDS.values() for band in bands}
