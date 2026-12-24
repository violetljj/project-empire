"""Trading halls and grain stores. Blender -b -t 2 -P artisan_exchange.py --
v2_market_west_europe [more IDs] [--output <proof directory>] [--compare <proof.png>]
"""
import argparse
from functools import partial
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from artisan_production import ATLAS, STYLES


WORK = HERE.parents[3] / "tmp/living-exchange"
RECIPES = {f"v2_{role}_{style}": (role, style) for role in ("market", "granary") for style in STYLES}


def build(role, style, footprint, work):
    if role == "market":
        from artisan_exchange_trade import market
        market(style, footprint, work)
    else:
        from artisan_exchange_stores import granary
        granary(style, footprint, work)


def install(atlas):
    for key, (role, style) in RECIPES.items():
        globals()[key] = partial(build, role, style)
        atlas.WORKSHOPS[key] = (__name__, key)


def check(path, footprint):
    import numpy as np
    from finish import glb_document
    from task263_inspect_atlas import count_faces
    doc = glb_document(path)
    prim, = [p for m in doc["meshes"] for p in m["primitives"]]
    attrs = prim["attributes"]
    bounds = doc["accessors"][attrs["POSITION"]]
    w, d = footprint
    front, tris, mask, _ = count_faces(path)
    if not (doc["nodes"][0]["name"] == path.stem + "__fitted"
            and doc["materials"][0]["occlusionTexture"]["texCoord"] == 1
            and {"TANGENT", "COLOR_0", "COLOR_1", "TEXCOORD_0", "TEXCOORD_1"} <= attrs.keys()
            and np.allclose(bounds["min"], [-w/2, 0., -d/2], atol=.001)
            and np.allclose(bounds["max"][::2], [w/2, d/2], atol=.001)
            and 0 < mask < front <= tris):
        raise ValueError(f"{path.name}: invalid atlas, triangle count or bounds")
    if tris > 6000:
        print(f"[art-review] {path.name}: {tris} triangles vs 6000 reference")
    print(f"[exchange] {path.stem}: {tris} tris; {bounds['max'][1]:.2f} high; {mask} team", flush=True)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+", choices=list(RECIPES))
    parser.add_argument("--output", type=Path, default=ATLAS)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--before", type=Path, default=ATLAS)
    args = parser.parse_args(argv)
    destination = args.output.resolve()
    if args.compare and args.before.resolve() == destination:
        parser.error("Use --output or --before to compare distinct sets of models.")
    import build_slice_atlases as atlas
    entries = atlas.registered_buildings()
    WORK.mkdir(parents=True, exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    for key in args.ids:
        entry = entries[key]
        path = destination / (key + ".glb")
        if args.check:
            check(path, entry["footprintTiles"])
            continue
        with TemporaryDirectory(prefix=key + "-", dir=WORK) as temp:
            scratch = Path(temp)
            source = scratch / "source"
            source.mkdir()
            output = scratch / "packed"
            output.mkdir()
            original = atlas.ATLAS
            try:
                atlas.ATLAS = output
                atlas.build(entry, source, scratch)
            finally:
                atlas.ATLAS = original
            packed = output / path.name
            check(packed, entry["footprintTiles"])
            packed.replace(path)
    if args.compare:
        from artisan_production_review import comparison
        comparison(args.ids, args.before.resolve(), destination, args.compare.resolve())


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
