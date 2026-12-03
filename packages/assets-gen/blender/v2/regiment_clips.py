"""Add scripted brace, charge and recoil actions to the desktop authoring rigs."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]

from regiment_pose import BRACE_SECONDS, RECOIL_SECONDS, brace, charge, recoil
from regiment_rig import RegimentRig, append_action, retain_streams
from single_mesh import Glb


DESKTOP = HERE / "authoring" / "desktop"
STYLES = ("west_europe", "steppe_nomad")
SPEARS = tuple(f"v2_{role}_{style}" for style in STYLES for role in ("spearman", "standard_bearer_spearman"))
RIDERS = tuple(f"v2_{role}_{style}" for style in STYLES for role in ("knight", "standard_bearer_heavy_cavalry"))


def author(source, reference, output, scratch, *, mounted):
    rig = RegimentRig(source, Glb(reference), scratch)
    rig.verify_import()
    doc = rig.glb.document
    mesh, = doc["meshes"]
    primitive, = mesh["primitives"]
    if doc["materials"][primitive["material"]]["name"] != "MAT_VAT_ATLAS":
        raise ValueError(f"{source.stem}: regiment clips need the single-mesh VAT model")
    actions = (("charge", rig.durations["run"], charge), ("recoil", RECOIL_SECONDS, recoil)) if mounted else (
        ("brace", BRACE_SECONDS, brace),
    )
    if len(rig.durations) + len(actions) > 8 or any(name in rig.durations for name, _, _ in actions):
        raise ValueError(f"{source.stem}: invalid set of source actions")
    retain_streams(rig.glb)
    for name, duration, pose in actions:
        append_action(rig.glb, name, duration, lambda ticks: pose(rig, ticks))
        print(f"{output.stem} {name} {duration:.3f}s", flush=True)
    rig.glb.write(output)


def bake(source, reference, destination, scratch, *, mounted, model_only, previous=None):
    from vat_bake import run

    output = scratch / destination.name
    author(source, reference, output, scratch, mounted=mounted)
    if not model_only:
        run(output, scratch / "vat", 30, False, reference=previous)
        meta = json.loads((scratch / "vat/vat.json").read_text(encoding="utf-8"))
        vat = destination.parent / "vat" / destination.stem
        vat.mkdir(parents=True, exist_ok=True)
        for filename in ("positions.png", "normals.png", "vat.json"):
            (scratch / "vat" / filename).replace(vat / filename)
        print(json.dumps({"id": destination.stem, "clips": [row["name"] for row in meta["clips"]]}), flush=True)
    output.replace(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=DESKTOP)
    parser.add_argument("--references", type=Path, help="Original rigged equipment GLBs, before atlas packing")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-only", action="store_true", help="Preview the authored skeletal GLB before baking VAT")
    parser.add_argument("ids", nargs="+", choices=SPEARS + RIDERS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.output.resolve() == args.models.resolve():
        parser.error("Use a separate authoring output directory")
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(prefix=".regiment-clips-", dir=args.output) as directory:
            scratch = Path(directory)
            name = f"{identity}.glb"
            source = args.models / name
            reference = args.references / name if args.references else source
            vat = args.models / "vat" / identity
            previous = (source, vat) if (vat / "vat.json").is_file() else None
            if not source.exists():
                if args.references is None:
                    parser.error(f"{identity} requires the standard reference assets")
                from regiment_flags import build_standard
                from single_mesh import combine

                reference = scratch / "standard.glb"
                build_standard(identity, args.references, reference)
                source = scratch / "packed.glb"
                combine(reference, source)
            bake(source, reference, args.output / name, scratch,
                 mounted=identity in RIDERS, model_only=args.model_only, previous=previous)


if __name__ == "__main__":
    main()
