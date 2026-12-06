"""Build selected authored military units and their matching 30 fps VAT."""

import argparse
from importlib import import_module
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
DESKTOP = HERE / "authoring" / "desktop"
SCRATCH = HERE.parents[3] / "tmp" / "task-269"
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

from finish import verify_glb
from task264_land_output import publish
from task269_atlases import combine_army_atlases
from task269_sources import CORE_BUILDERS
from vat_bake import run as bake_vat


UNITS = {
    "v2_militia_west_europe": "task269_militia",
    "v2_militia_steppe_nomad": "task269_militia_steppe",
    "v2_scout_cavalry_steppe_nomad": "task269_scout",
    "v2_scout_cavalry_west_europe": "task269_scout_west",
    "v2_skirmisher_steppe_nomad": "task269_skirmisher",
    "v2_skirmisher_west_europe": "task269_skirmisher_west",
    **CORE_BUILDERS,
}
CLIPS = {"idle", "walk", "run", "attack", "death"}
EXTRA_CLIPS = {
    "v2_spearman_west_europe": {"brace"},
    "v2_spearman_steppe_nomad": {"brace"},
    "v2_knight_west_europe": {"charge", "recoil"},
}


def package(raw, identity, output, stage, thin_materials):
    doc, _ = verify_glb(raw, 6000)
    parts = doc["meshes"][0]["primitives"]
    materials = [doc["materials"][p["material"]] for p in parts]
    backs = {m["name"] for m in materials if m.get("doubleSided", False)}
    if backs - thin_materials:
        raise ValueError(f"{identity}: undeclared double-sided surfaces: {sorted(backs - thin_materials)}")
    expected = CLIPS.union(EXTRA_CLIPS.get(identity, ()))
    if {clip["name"] for clip in doc["animations"]} != expected:
        raise ValueError(f"{identity}: expected {sorted(expected)}")

    packed = stage / (identity + ".glb")
    report = combine_army_atlases(identity, raw, packed)
    final, counts = verify_glb(packed, 6000)
    mesh, = final["meshes"]
    part, = mesh["primitives"]
    if (not report["teamTriangles"] or part["extras"].get("empireTeamColorAttribute") != "COLOR_0.r"
            or final["materials"][part["material"]].get("doubleSided")):
        raise ValueError(f"{identity}: missing team mask or a double-sided final atlas")
    vat = stage / "vat"
    bake_vat(packed, vat, 30, False)
    publish(packed, vat, output)
    print(json.dumps({"id": identity, **counts, "extraBackFaces": report["doubleSidedTriangles"],
                      "teamTriangles": report["teamTriangles"]}), flush=True)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", choices=sorted(UNITS), nargs="+")
    parser.add_argument("--output", type=Path, default=DESKTOP)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--raw-dir", type=Path, help="Use previously exported multipart <id>.glb files")
    args = parser.parse_args(argv)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(dir=SCRATCH, prefix="army-stage-") as directory:
            stage = Path(directory)
            builder = import_module(UNITS[identity])
            if args.raw_dir is None:
                raw = builder.build(stage / "source", threads=args.threads)
            else:
                raw = args.raw_dir / (identity + ".glb")
            package(raw, identity, output, stage, getattr(builder, "THIN_MATERIALS", set()))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
