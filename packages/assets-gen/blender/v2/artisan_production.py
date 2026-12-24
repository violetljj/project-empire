"""Standalone sawyers, ore windlasses and farm plots. Blender -b -t 2 -P
artisan_production.py -- <IDs...> [--output path]; --all selects this family only.
Pass --compare <output.png> to compare the packed proof and the checked-in atlas.
"""
import argparse
import json
from functools import partial
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ATLAS = HERE / "authoring/building-atlases"
WORK = HERE.parents[3] / "tmp" / "pass-production"
STYLES = ("west_europe", "east_asia", "steppe_nomad", "desert_oasis",
          "nordic_viking", "byzantine_med", "meso_sun", "ironforge_guild")
RECIPES = {f"v2_{role}_{style}": (role, style) for style in STYLES
           for role in ("lumber_camp", "mining_camp", "farm")}


def install(atlas):
    """Register with build_slice_atlases before resolving the existing workshops."""
    from artisan_production_yards import build
    from artisan_production_farms import farm
    for key, (role, style) in RECIPES.items():
        globals()[key] = partial(farm, style) if role == "farm" else partial(build, role, style)
        atlas.WORKSHOPS[key] = (__name__, key)


def mark_fitted(path):
    """Tell the desktop dressing pass these plots already carry all fittings.

    Only the node is a feature marker. Leave the mesh ID and the entire BIN
    chunk (including AO, vertex masks and compressed textures) byte-identical.
    """
    raw = path.read_bytes()
    magic, version, total, size, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, total, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError(f"{path.name}: malformed GLB header")
    doc = json.loads(raw[20:20+size])
    node, = doc["nodes"]
    if node["name"].endswith("__fitted"):
        return
    node["name"] += "__fitted"
    header = json.dumps(doc, separators=(",", ":")).encode("utf8")
    header += b" " * (-len(header) % 4)
    length = len(raw) + len(header) - size
    path.write_bytes(struct.pack("<4sIII4s", magic, version, length, len(header), kind)
                     + header + raw[20+size:])


def check(path):
    from finish import glb_document
    import numpy as np
    from task263_inspect_atlas import count_faces
    doc = glb_document(path)
    prim, = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    mat, = doc["materials"]
    attrs = prim["attributes"]
    pos = doc["accessors"][attrs["POSITION"]]
    radius = 1.5 if RECIPES[path.stem][0] == "farm" else 1.
    triangles = doc["accessors"][prim["indices"]]["count"] // 3
    if not (doc["nodes"][0]["name"].endswith("__fitted")
            and mat["name"] == "MAT_BUILDING_ATLAS" and mat["occlusionTexture"]["texCoord"] == 1
            and {"TANGENT", "COLOR_0", "COLOR_1", "TEXCOORD_0", "TEXCOORD_1"} <= attrs.keys()
            and np.allclose(pos["min"], [-radius, 0., -radius], atol=.001)
            and np.allclose(pos["max"][::2], [radius, radius], atol=.001) and 0 < triangles):
        raise ValueError(f"{path.name}: invalid atlas layout, footprint or triangle count")
    if triangles > 6000:
        print(f"[art-review] {path.name}: {triangles} triangles vs 6000 reference")
    _, _, team, _ = count_faces(path)
    if not 0 < team < triangles:
        raise ValueError(f"{path.name}: missing team mask")
    print(f"[workshop] {path.name} {triangles} tris; {pos['max'][1]:.2f} tall; {team} team triangles",
          flush=True)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--output", type=Path, default=ATLAS)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--before", type=Path, default=ATLAS)
    args = parser.parse_args(argv)
    ids = list(RECIPES) if args.all else args.ids
    if not ids or args.all and args.ids or not RECIPES.keys() >= set(ids):
        parser.error("Supply explicit v2 lumber/mining camp or farm IDs or --all")
    WORK.mkdir(parents=True, exist_ok=True)
    import build_slice_atlases as atlas
    entries = atlas.registered_buildings()
    destination = args.output.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    if args.compare and args.before.resolve() == destination:
        parser.error("--compare requires different source and destination trees")
    for key in ids:
        path = destination / (key + ".glb")
        if args.check:
            check(path)
            continue
        entry = entries[key]
        with TemporaryDirectory(prefix=key+"-", dir=WORK) as tmp:
            scratch = Path(tmp)
            raw = scratch / "source"
            raw.mkdir()
            atlas.ATLAS = scratch / "packed"
            atlas.ATLAS.mkdir()
            atlas.build(entry, raw, scratch)
            packed = atlas.ATLAS / path.name
            check(packed)
            packed.replace(path)
    if args.compare:
        from artisan_production_review import comparison
        comparison(ids, args.before.resolve(), destination, args.compare.resolve())


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
